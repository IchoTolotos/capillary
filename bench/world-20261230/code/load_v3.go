// Benchmark client v3: fixes v2 harness audit findings:
// - Fresh http.Transport per closed-loop phase (eliminates Go LIFO keep-alive pinning to 1 SO_REUSEPORT loop)
// - Isolated peak16 / peak8 modes (eliminates trailing zombie queries after failed open-loop steps)
// - 200-point reverse warmup in houses mode (eliminates cold-JVM JIT spike)
// - GeoRS reverse defaults to &layers=house,poi for future runs (v3 archive carries over v2's &layers=house GeoRS run)
package main

import (
	"bufio"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"io"
	"math/rand"
	"net/http"
	"net/url"
	"os"
	"runtime"
	"sort"
	"strconv"
	"sync"
	"time"
)

type Query struct {
	Index   int
	Q, Kind string
	Cc      string
	X, Y    float64
	Path    string
}
type Hit struct {
	Geometry   struct{ Coordinates []float64 }
	Properties struct {
		Id          any
		Osm_id      any
		Osm_type    string
		Name        string
		Housenumber string
		Address     struct{ Housenumber string }
		Accuracy    string
		Estimated   bool
		Street      string
	}
}
type Body struct {
	Features   []Hit
	Incomplete bool
}
type Job struct {
	ID    int
	Q     *Query
	Due   int64
	Phase string
}
type Row struct {
	ID              int
	Query           int
	Phase           string
	Due, Sent, Done int64
	Status          int
	Error           string
	Incomplete      bool
	Count           int
	Hits            [][]any
	Hash            string
	Bytes           int
}

var start = time.Now()
var openTransport = &http.Transport{MaxIdleConnsPerHost: 256, MaxIdleConns: 256, DisableCompression: true}
var fastClient = &http.Client{Timeout: 2 * time.Second, Transport: openTransport}

func newClosedClient(conc int) (*http.Client, *http.Transport) {
	tr := &http.Transport{MaxIdleConnsPerHost: conc, MaxIdleConns: conc, DisableCompression: true}
	return &http.Client{Timeout: 10 * time.Second, Transport: tr}, tr
}

func now() int64 { return time.Since(start).Nanoseconds() }
func must(e error) {
	if e != nil {
		panic(e)
	}
}
func number(s string) int { n, e := strconv.Atoi(s); must(e); return n }

func buildPath(engine, mode string, q Query) string {
	if q.Kind == "reverse" {
		layer := "&layer=house"
		if engine == "geo" {
			layer = "&layers=house,poi"
		}
		if engine == "og" {
			layer = "&layer=address"
		}
		return fmt.Sprintf("/reverse?lon=%.7f&lat=%.7f&limit=5", q.X, q.Y) + layer
	}
	pre := q.Kind == "prefix" || q.Kind == "town-prefix"
	p, extra := "/api", ""
	if engine == "geo" {
		p = "/search"
		extra = "&autocomplete=" + strconv.FormatBool(pre)
	}
	if engine == "og" {
		p = "/geocode"
		if pre {
			p = "/autocomplete"
		}
	}
	return p + "?q=" + url.QueryEscape(q.Q) + "&limit=5" + extra
}

func record(j Job) Row { return Row{ID: j.ID, Query: j.Q.Index, Phase: j.Phase, Due: j.Due, Count: -1} }

func doRequest(cl *http.Client, j Job) Row {
	r := record(j)
	r.Sent = now()
	res, err := cl.Get(j.Q.Path)
	if err != nil {
		r.Done = now()
		r.Error = err.Error()
		return r
	}
	r.Status = res.StatusCode
	b, err := io.ReadAll(io.LimitReader(res.Body, 4<<20))
	res.Body.Close()
	r.Done = now()
	r.Bytes = len(b)
	if err != nil {
		r.Error = err.Error()
		return r
	}
	var d Body
	err = json.Unmarshal(b, &d)
	if err != nil || d.Features == nil || r.Status != 200 {
		r.Error = fmt.Sprintf("invalid response: %v %.160s", err, b)
		return r
	}
	r.Count = len(d.Features)
	r.Incomplete = d.Incomplete
	for _, h := range d.Features {
		a := h.Properties
		pt := h.Geometry.Coordinates
		if len(pt) < 2 {
			r.Error = "invalid coordinates"
			return r
		}
		n := a.Housenumber
		if n == "" {
			n = a.Address.Housenumber
		}
		r.Hits = append(r.Hits, []any{a.Id, a.Osm_type, a.Osm_id, pt[0], pt[1], n, a.Name, a.Accuracy, a.Estimated, a.Street})
	}
	buf, e := json.Marshal([]any{r.Incomplete, r.Hits})
	must(e)
	r.Hash = fmt.Sprintf("%x", sha256.Sum256(buf))
	return r
}

// Deterministic stratified subset of size `target` preserving exact (kind, isKR) proportions.
func stratifiedSubset(queries []Query, target int, seed int64) []Query {
	groups := map[string][]Query{}
	keys := []string{}
	for _, q := range queries {
		k := q.Kind
		if q.Cc == "KR" {
			k += ":KR"
		}
		if _, ok := groups[k]; !ok {
			keys = append(keys, k)
		}
		groups[k] = append(groups[k], q)
	}
	sort.Strings(keys)
	rng := rand.New(rand.NewSource(seed))
	out := make([]Query, 0, target+len(keys))
	total := len(queries)
	for _, k := range keys {
		g := groups[k]
		rng.Shuffle(len(g), func(i, j int) { g[i], g[j] = g[j], g[i] })
		take := (len(g)*target + total/2) / total
		if take < 1 && len(g) > 0 {
			take = 1
		}
		if take > len(g) {
			take = len(g)
		}
		out = append(out, g[:take]...)
	}
	rng.Shuffle(len(out), func(i, j int) { out[i], out[j] = out[j], out[i] })
	if len(out) > target {
		out = out[:target]
	}
	return out
}

func main() {
	engine, base, mode := os.Args[1], os.Args[2], os.Args[3]
	seed := number(os.Args[4])
	file := "inputs/queries.jsonl"
	if mode == "houses" {
		file = "inputs/reverse.jsonl"
	}
	f, e := os.Open(file)
	must(e)
	sc := bufio.NewScanner(f)
	var rawQueries []Query
	for sc.Scan() {
		var q Query
		must(json.Unmarshal(sc.Bytes(), &q))
		q.Path = base + buildPath(engine, mode, q)
		rawQueries = append(rawQueries, q)
	}
	must(sc.Err())
	f.Close()

	queries := make([]Query, len(rawQueries))
	copy(queries, rawQueries)
	rand.New(rand.NewSource(int64(seed))).Shuffle(len(queries), func(i, j int) { queries[i], queries[j] = queries[j], queries[i] })

	out := bufio.NewWriterSize(os.Stdout, 1<<20)
	enc := json.NewEncoder(out)
	var encMu sync.Mutex

	id := 0
	start = time.Now()
	fmt.Fprintln(os.Stderr, "epoch_ns", start.UnixNano())

	// Closed-loop fixed-count runner with its own fresh http.Transport.
	runClosedCount := func(name string, list []Query, conc int) {
		cl, tr := newClosedClient(conc)
		defer tr.CloseIdleConnections()
		total := len(list)
		first := now()
		ch := make(chan int, conc*2)
		var wg sync.WaitGroup
		var statMu sync.Mutex
		times := make([]int64, 0, total)
		bad, inc := 0, 0
		baseID := id
		id += total
		for w := 0; w < conc; w++ {
			wg.Add(1)
			go func() {
				defer wg.Done()
				for idx := range ch {
					t := now()
					j := Job{ID: baseID + idx, Q: &list[idx], Due: t, Phase: name}
					r := doRequest(cl, j)
					encMu.Lock()
					must(enc.Encode(r))
					encMu.Unlock()
					statMu.Lock()
					if r.Error != "" || r.Status != 200 {
						bad++
						times = append(times, 10000000000)
					} else {
						if r.Incomplete {
							inc++
						}
						times = append(times, r.Done-r.Sent)
					}
					statMu.Unlock()
				}
			}()
		}
		for i := 0; i < total; i++ {
			ch <- i
		}
		close(ch)
		wg.Wait()
		must(out.Flush())
		elapsed := now() - first
		sort.Slice(times, func(i, j int) bool { return times[i] < times[j] })
		p99 := int64(0)
		if len(times) > 0 {
			p99 = times[(99*len(times)-1)/100]
		}
		fmt.Fprintln(os.Stderr, name, "first_ns", first, "elapsed_ns", elapsed, "requests", total, "errors", bad, "drops", 0, "incomplete", inc, "drained", 0, "p99_ns", p99, "lag99_ns", 0, "pass", bad == 0 && inc == 0)
	}

	// Closed-loop fixed-duration saturation runner with per-worker fresh TCP connections.
	runClosedDuration := func(name string, secs, conc, offset int) {
		first := now()
		deadline := first + int64(secs)*1e9
		var wg sync.WaitGroup
		var mu sync.Mutex
		nextIdx := 0
		times := make([]int64, 0, 16384)
		bad, inc := 0, 0
		for w := 0; w < conc; w++ {
			wg.Add(1)
			go func() {
				defer wg.Done()
				// Dedicated per-worker Transport ensures `conc` independent TCP sockets
				// with zero cross-worker LIFO pooling bias across SO_REUSEPORT listeners.
				wcl, wtr := newClosedClient(1)
				defer wtr.CloseIdleConnections()
				for now() < deadline {
					mu.Lock()
					idx := nextIdx
					nextIdx++
					reqID := id
					id++
					mu.Unlock()
					q := &queries[(offset+idx)%len(queries)]
					t := now()
					j := Job{ID: reqID, Q: q, Due: t, Phase: name}
					r := doRequest(wcl, j)
					encMu.Lock()
					must(enc.Encode(r))
					encMu.Unlock()
					mu.Lock()
					if r.Error != "" || r.Status != 200 {
						bad++
						times = append(times, 10000000000)
					} else {
						if r.Incomplete {
							inc++
						}
						times = append(times, r.Done-r.Sent)
					}
					mu.Unlock()
				}
			}()
		}
		wg.Wait()
		must(out.Flush())
		elapsed := now() - first
		total := len(times)
		sort.Slice(times, func(i, j int) bool { return times[i] < times[j] })
		p99 := int64(0)
		if total > 0 {
			p99 = times[(99*total-1)/100]
		}
		fmt.Fprintln(os.Stderr, name, "first_ns", first, "elapsed_ns", elapsed, "requests", total, "errors", bad, "drops", 0, "incomplete", inc, "drained", 0, "p99_ns", p99, "lag99_ns", 0, "pass", total > 0 && bad*100 < 5*total)
	}

	// Open-loop fixed-rate runner (for ladder, sustained, houses).
	jobs := make(chan Job, 256)
	rows := make(chan Row, 4096)
	slots := make(chan struct{}, 256)
	for i := 0; i < 256; i++ {
		go func() {
			for j := range jobs {
				r := doRequest(fastClient, j)
				<-slots
				rows <- r
			}
		}()
	}

	runOpen := func(name string, rate, secs, offset int) (bool, int, int, int64) {
		total := secs * rate
		var wg sync.WaitGroup
		wg.Add(1)
		var bad, inc, drop, late, valid int
		var p99 int64
		var ok bool
		first := now() + 10000000
		go func() {
			defer wg.Done()
			times := make([]int64, 0, total)
			lags := make([]int64, 0, total)
			for i := 0; i < total; i++ {
				r := <-rows
				encMu.Lock()
				must(enc.Encode(r))
				encMu.Unlock()
				if r.Sent == 0 {
					drop++
				} else {
					lags = append(lags, r.Sent-r.Due)
				}
				if r.Error != "" || r.Status != 200 {
					bad++
					times = append(times, 2000000000)
					continue
				}
				if r.Incomplete {
					inc++
				}
				if r.Done > first+int64(secs)*1e9 {
					late++
				}
				valid++
				times = append(times, r.Done-r.Due)
			}
			must(out.Flush())
			elapsed := now() - first
			sort.Slice(times, func(i, j int) bool { return times[i] < times[j] })
			sort.Slice(lags, func(i, j int) bool { return lags[i] < lags[j] })
			p99 = times[(99*total-1)/100]
			lag := int64(-1)
			if len(lags) > 0 {
				lag = lags[(99*len(lags)-1)/100]
			}
			complete := valid - inc
			ok = complete*100 >= 95*total && p99 <= 1500000000
			fmt.Fprintln(os.Stderr, name, "first_ns", first, "elapsed_ns", elapsed, "requests", total, "errors", bad, "drops", drop, "incomplete", inc, "drained", late, "p99_ns", p99, "lag99_ns", lag, "pass", ok)
		}()
		for i := 0; i < total; i++ {
			due := first + int64(i)*1e9/int64(rate)
			if wait := due - now(); wait > 0 {
				time.Sleep(time.Duration(wait))
			}
			j := Job{id, &queries[(i+offset)%len(queries)], due, name}
			id++
			select {
			case slots <- struct{}{}:
				jobs <- j
			default:
				r := record(j)
				r.Done = now()
				r.Error = "concurrency limit"
				rows <- r
			}
		}
		wg.Wait()
		return ok, valid - inc, total, p99
	}

	switch mode {
	case "quality":
		subset := stratifiedSubset(rawQueries, 12000, 301)
		runClosedCount("quality", subset, 4)
	case "ladder":
		runClosedCount("warmup", queries[:500], 4)
		off := 500
		ok5, _, _, _ := runOpen("step5", 5, 30, off)
		off += 150
		if !ok5 {
			runOpen("step1", 1, 30, off)
			off += 30
			runOpen("step2", 2, 30, off)
			off += 60
		} else {
			for _, rate := range []int{10, 25, 50, 100, 200, 400, 600, 800} {
				ok, _, _, _ := runOpen(fmt.Sprintf("step%d", rate), rate, 30, off)
				off += rate * 30
				if !ok {
					break
				}
			}
		}
	case "peak16":
		// Clean isolated container: 500-query warmup + 30s closed-loop conc=16 saturation.
		runClosedCount("warmup", queries[:500], 4)
		runClosedDuration("peak16", 30, 16, 500)
	case "peak8":
		// Clean isolated container under RAM cap: 200-query warmup + 30s closed-loop conc=8 saturation.
		runClosedCount("warmup", queries[:200], 4)
		runClosedDuration("peak8", 30, 8, 200)
	case "sustained":
		rate := number(os.Args[5])
		secs := number(os.Args[6])
		runClosedCount("warmup", queries[:500], 4)
		runOpen("sustained", rate, secs, 500)
	case "memcap":
		// 200-query closed-loop warmup + 30s open-loop steps up to 200/s.
		runClosedCount("warmup", queries[:200], 4)
		off := 200
		ok5, _, _, _ := runOpen("step5", 5, 30, off)
		off += 150
		if !ok5 {
			runOpen("step1", 1, 30, off)
			off += 30
			runOpen("step2", 2, 30, off)
			off += 60
		} else {
			for _, rate := range []int{10, 25, 50, 100, 200} {
				ok, _, _, _ := runOpen(fmt.Sprintf("step%d", rate), rate, 30, off)
				off += rate * 30
				if !ok {
					break
				}
			}
		}
	case "houses":
		if len(queries) != 6000 {
			panic("wrong count")
		}
		// 200-point closed-loop warmup from the tail of the shuffled list (avoids JVM cold-JIT artifact).
		runClosedCount("warmup", queries[len(queries)-200:], 4)
		runOpen("reverse", 100, 60, 0)
	default:
		panic(mode)
	}
	close(jobs)
	openTransport.CloseIdleConnections()
	runtime.KeepAlive(fastClient)
}
