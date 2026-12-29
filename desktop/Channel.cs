// An owned process communicates through anonymous pipes. No TCP listener is opened.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Collections.Concurrent;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using Map = System.Collections.Generic.Dictionary<string, object>;

namespace HumanBell {
    internal static class Fields {
        internal static object Get(this Map obj, string key) {
            object value;
            return obj != null && obj.TryGetValue(key, out value) ? value : null;
        }
        internal static string S(this Map obj, string key) => obj.Get(key) as string ?? "";
        internal static bool Flag(this Map obj, string key) => obj.Get(key) is bool b && b;
        internal static double N(this Map obj, string key) => Convert.ToDouble(obj.Get(key) ?? 0);
        internal static Map Obj(this Map obj, string key) => obj.Get(key) as Map;
        internal static IEnumerable<Map> Rows(this Map obj, string key) =>
            (obj.Get(key) as IEnumerable ?? new object[0]).OfType<Map>();
        internal static string[] Strings(this Map obj, string key) =>
            (obj.Get(key) as IEnumerable ?? new object[0]).OfType<string>().ToArray();
        internal static bool Field(this Map c) => c.S("kind")=="activity";
        internal static bool Active(this Map c) =>
            c.S("status") is "offered" or "started" or "snoozed";
        internal static bool Waiting(this Map c) => c.S("status") is "offered" or "started";
        internal static Map Step(this Map c) => c.Obj(c.S("mode") == "tiny" ? "tiny" : "step");
        internal static JavaScriptSerializer Serializer() =>
            new JavaScriptSerializer { MaxJsonLength = 24 * 1024 * 1024, RecursionLimit = 30 };
    }

    internal sealed class Channel : IDisposable {
        readonly BlockingCollection<Map> requests = new BlockingCollection<Map>();
        volatile bool stop;
        Thread worker;
        readonly Action<Map, Map> post;
        internal Channel(Action<Map, Map> onResult) { post = onResult; }
        internal void Send(Map msg) {
            if (!stop) requests.TryAdd(msg);
        }
        internal void Start() {
            worker = new Thread(Loop) {Name = "HumanBell local channel", IsBackground = true};
            worker.Start();
        }
        void Loop() {
            // A single ordered reader/writer prevents a stale background sync from
            // overtaking a button action. Never replay user input on a failed write.
            var json = Fields.Serializer();
            var path = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "HumanBell.exe");
            int backoff = 1;
            while (!stop) {
                if (!File.Exists(path)) {
                    post(null, new Map {{"ok",false},{"error","missing_engine"}});
                    WaitBeforeRetry(5);
                    continue;
                }
                using (var child = new Process()) {
                    child.StartInfo = new ProcessStartInfo(path, "--desktop-pipe") {
                        CreateNoWindow = true, RedirectStandardInput = true,
                        RedirectStandardOutput = true, UseShellExecute = false,
                        StandardOutputEncoding = new UTF8Encoding(false),
                        WorkingDirectory = Path.GetDirectoryName(path),
                    };
                    try {
                        child.Start();
                        var stream = child.StandardInput.BaseStream;
                        var tag = "";
                        bool initial = true;
                        while (!stop) {
                            Map action = null;
                            if (!initial) requests.TryTake(out action, 950);
                            if (stop) break;
                            initial = false;
                            var message = action ?? new Map {{"op","sync"},{"since",tag}};
                            var bytes = Encoding.UTF8.GetBytes(json.Serialize(message) + "\n");
                            stream.Write(bytes, 0, bytes.Length);
                            stream.Flush();
                            var line = child.StandardOutput.ReadLine();
                            if (line == null) break;
                            var state = json.Deserialize<Map>(line);
                            if (state == null) break;
                            backoff = 1;
                            if (state.Flag("same")) continue;
                            tag = state.S("tag");
                            if (!stop) post(action, state);
                        }
                    } catch (Exception) {
                        // Report no contents from the local channel, even on errors.
                    } finally {
                        try { child.StandardInput.Close(); } catch { }
                        try { child.WaitForExit(800); } catch { }
                    }
                }
                if (stop) break;
                while (requests.TryTake(out _)) { }
                post(null, new Map {{"ok",false},{"error","disconnected"}});
                WaitBeforeRetry(backoff);
                backoff = Math.Min(12, backoff * 2);
            }
        }
        void WaitBeforeRetry(int seconds) {
            for (int n = 0; n < seconds * 10 && !stop; ++n) Thread.Sleep(100);
        }
        public void Dispose() {
            stop = true;
            requests.TryAdd(new Map());
            worker?.Join(1400);
        }
    }
}
