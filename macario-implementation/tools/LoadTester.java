// tools/LoadTester.java   (owner: Macario)
//
// Opens N WebSocket clients to /ws for D seconds and reports how many snapshots each received,
// the mean gap between snapshots and the largest gap. It also times M GET /kpis requests.
// It uses only the JDK (java.net.http, Java 11+), so there are no dependencies.
//
//   javac tools/LoadTester.java -d tools
//   java -cp tools LoadTester ws://localhost:8000/ws 50 30 http://localhost:8000/kpis 200
//
// NOTE: this file has not been compiled in the development environment (no JDK compiler there).
// Compile it once with a JDK and fix anything javac reports before using it in the report.

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.WebSocket;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.atomic.AtomicLong;

public class LoadTester {

    /** Counts complete text messages and the gaps between them for one connection. */
    static final class Listener implements WebSocket.Listener {
        final AtomicLong messages = new AtomicLong();
        final AtomicLong maxGapMs = new AtomicLong();
        final AtomicLong totalGapMs = new AtomicLong();
        volatile long lastAt = 0;
        volatile Throwable error = null;

        @Override
        public CompletionStage<?> onText(WebSocket ws, CharSequence data, boolean last) {
            if (last) {                       // a snapshot may arrive in several frames
                long now = System.currentTimeMillis();
                if (lastAt != 0) {
                    long gap = now - lastAt;
                    totalGapMs.addAndGet(gap);
                    maxGapMs.accumulateAndGet(gap, Math::max);
                }
                lastAt = now;
                messages.incrementAndGet();
            }
            ws.request(1);
            return null;
        }

        @Override
        public void onError(WebSocket ws, Throwable t) {
            error = t;
        }
    }

    public static void main(String[] args) throws Exception {
        String wsUrl = args.length > 0 ? args[0] : "ws://localhost:8000/ws";
        int clients = args.length > 1 ? Integer.parseInt(args[1]) : 20;
        int seconds = args.length > 2 ? Integer.parseInt(args[2]) : 20;
        String restUrl = args.length > 3 ? args[3] : "http://localhost:8000/kpis";
        int requests = args.length > 4 ? Integer.parseInt(args[4]) : 100;

        HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();

        // ---- WebSocket fan-out
        List<Listener> listeners = new ArrayList<>();
        List<WebSocket> sockets = new ArrayList<>();
        List<CompletableFuture<WebSocket>> pending = new ArrayList<>();
        for (int i = 0; i < clients; i++) {
            Listener l = new Listener();
            listeners.add(l);
            pending.add(http.newWebSocketBuilder().buildAsync(URI.create(wsUrl), l));
        }
        int connected = 0;
        for (CompletableFuture<WebSocket> f : pending) {
            try {
                sockets.add(f.get());
                connected++;
            } catch (Exception e) {
                System.err.println("connect failed: " + e.getMessage());
            }
        }
        System.out.printf("connected %d/%d clients, listening for %d s...%n", connected, clients, seconds);
        Thread.sleep(seconds * 1000L);
        for (WebSocket ws : sockets) {
            ws.sendClose(WebSocket.NORMAL_CLOSURE, "done");
        }

        long total = 0, worstGap = 0, gapSum = 0, gapCount = 0, errors = 0;
        long minMsgs = Long.MAX_VALUE;
        for (Listener l : listeners) {
            long m = l.messages.get();
            total += m;
            minMsgs = Math.min(minMsgs, m);
            worstGap = Math.max(worstGap, l.maxGapMs.get());
            gapSum += l.totalGapMs.get();
            gapCount += Math.max(0, m - 1);
            if (l.error != null) errors++;
        }
        System.out.printf("snapshots: total %d, per client min %d, mean %.1f%n",
                total, minMsgs == Long.MAX_VALUE ? 0 : minMsgs, (double) total / Math.max(1, clients));
        System.out.printf("gap between snapshots: mean %.0f ms, worst %d ms; clients with errors: %d%n",
                gapCount == 0 ? 0.0 : (double) gapSum / gapCount, worstGap, errors);

        // ---- REST latency
        long[] ms = new long[requests];
        int failures = 0;
        HttpRequest req = HttpRequest.newBuilder(URI.create(restUrl)).timeout(Duration.ofSeconds(5)).GET().build();
        for (int i = 0; i < requests; i++) {
            long t0 = System.nanoTime();
            try {
                HttpResponse<String> r = http.send(req, HttpResponse.BodyHandlers.ofString());
                if (r.statusCode() != 200) failures++;
            } catch (Exception e) {
                failures++;
            }
            ms[i] = (System.nanoTime() - t0) / 1_000_000;
        }
        Arrays.sort(ms);
        if (requests > 0) {
            System.out.printf("GET %s x%d: p50 %d ms, p95 %d ms, max %d ms, failures %d%n", restUrl, requests,
                    ms[requests / 2], ms[(int) Math.min(requests - 1, Math.floor(requests * 0.95))],
                    ms[requests - 1], failures);
        }
    }
}
