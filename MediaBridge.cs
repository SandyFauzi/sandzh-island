// Event-driven Windows media + optional CPU temperature provider. No polling loop.
using System;
using System.Text;
using System.IO;
using System.Threading;
using System.Management;
using System.Web.Script.Serialization;
using System.Reflection;
using System.Linq;
using System.Linq.Expressions;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Threading.Tasks;

class MediaBridge {
    static readonly AutoResetEvent Changed = new AutoResetEvent(true);
    static readonly object OutputLock = new object();
    static readonly JavaScriptSerializer Json = new JavaScriptSerializer();
    static object Manager;
    static object Session;
    static readonly List<Tuple<object, EventInfo, object, Delegate>> Subscriptions = new List<Tuple<object, EventInfo, object, Delegate>>();
    static Type WinType(string name) { return Type.GetType(name + ", " + name.Substring(0, name.LastIndexOf('.')) + ", ContentType=WindowsRuntime", true); }
    static object Call(object target, string method) { return target.GetType().GetMethod(method).Invoke(target, null); }
    static object Property(object target, string name) { return target.GetType().GetProperty(name).GetValue(target, null); }
    static int MetadataChanged = 1;
    public static void Wake() { Interlocked.Exchange(ref MetadataChanged, 1); Changed.Set(); }
    public static void WakePlayback() { Changed.Set(); }
    static void Subscribe(object target, string name, string callback = "Wake") {
        var e = target.GetType().GetEvent(name);
        var parameters = e.EventHandlerType.GetMethod("Invoke").GetParameters().Select(p => Expression.Parameter(p.ParameterType)).ToArray();
        var handler = Expression.Lambda(e.EventHandlerType, Expression.Call(typeof(MediaBridge).GetMethod(callback)), parameters).Compile();
        var token = e.GetAddMethod().Invoke(target, new object[] { handler });
        Subscriptions.Add(Tuple.Create(target, e, token, handler));
    }
    static object Await(object operation, string resultName) {
        var ext = Assembly.LoadFrom(System.IO.Path.Combine(RuntimeEnvironment.GetRuntimeDirectory(), "System.Runtime.WindowsRuntime.dll")).GetType("System.WindowsRuntimeSystemExtensions");
        var method = ext.GetMethods().First(m => m.Name == "AsTask" && m.IsGenericMethod && m.GetParameters().Length == 1 && m.GetParameters()[0].ParameterType.Name == "IAsyncOperation`1");
        var task = (Task)method.MakeGenericMethod(WinType(resultName)).Invoke(null, new object[] { operation });
        if (!task.Wait(4000)) throw new TimeoutException();
        return task.GetType().GetProperty("Result").GetValue(task, null);
    }
    static string TemperatureNamespace;
    static bool TemperatureChecked;

    static void Output(object value) {
        lock (OutputLock) { Console.WriteLine(Json.Serialize(value)); Console.Out.Flush(); }
    }
    static string Artwork(object reference) {
        if (reference == null) return null;
        try {
            var streams = "Windows.Storage.Streams.";
            var open = WinType(streams + "IRandomAccessStreamReference").GetMethod("OpenReadAsync");
            var random = Await(open.Invoke(reference, null), streams + "IRandomAccessStreamWithContentType");
            using (random as IDisposable) {
                var api = WinType(streams + "IRandomAccessStream");
                var size = Convert.ToInt64(api.GetProperty("Size").GetValue(random, null));
                if (size < 1 || size > 512 * 1024) return null;
                var input = api.GetMethod("GetInputStreamAt").Invoke(random, new object[] { (ulong)0 });
                var ext = Assembly.LoadFrom(Path.Combine(RuntimeEnvironment.GetRuntimeDirectory(), "System.Runtime.WindowsRuntime.dll"))
                                  .GetType("System.IO.WindowsRuntimeStreamExtensions");
                var method = ext.GetMethods().First(m => m.Name == "AsStreamForRead" && m.GetParameters().Length == 1);
                using (var stream = (Stream)method.Invoke(null, new object[] { input }))
                using (var reader = new BinaryReader(stream)) {
                    var bytes = reader.ReadBytes((int)size);
                    return bytes.Length == size ? Convert.ToBase64String(bytes) : null;
                }
            }
        } catch { return null; }
    }

    static object Timeline(object playback) {
        try {
            var timeline = Call(Session, "GetTimelineProperties");
            var start = (TimeSpan)Property(timeline, "StartTime");
            var duration = ((TimeSpan)Property(timeline, "EndTime") - start).TotalSeconds;
            if (duration <= 0) return null;
            return new {
                duration = duration, position = ((TimeSpan)Property(timeline, "Position") - start).TotalSeconds,
                updated = (((DateTimeOffset)Property(timeline, "LastUpdatedTime")).UtcDateTime -
                           new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc)).TotalSeconds,
                rate = Convert.ToDouble(Property(playback, "PlaybackRate") ?? 1.0)
            };
        } catch { return null; }
    }

    static void Refresh() {
        bool metadata = Interlocked.Exchange(ref MetadataChanged, 0) != 0;
        var current = Call(Manager, "GetCurrentSession");
        if (current != Session) {
            if (Session != null) {
                foreach (var entry in Subscriptions.Where(x => x.Item1 == Session).ToArray()) {
                    entry.Item2.GetRemoveMethod().Invoke(Session, new object[] { entry.Item3 });
                    Subscriptions.Remove(entry);
                }
            }
            Session = current;
            metadata = true;
            if (Session != null) {
                Subscribe(Session, "MediaPropertiesChanged");
                Subscribe(Session, "PlaybackInfoChanged", "WakePlayback");
                Subscribe(Session, "TimelinePropertiesChanged", "WakePlayback");
            }
        }
        if (Session == null) { Output(new { title = "", artist = "", playing = false, available = true }); return; }
        var playback = Call(Session, "GetPlaybackInfo");
        bool playing = Property(playback, "PlaybackStatus").ToString() == "Playing";
        var timeline = Timeline(playback);
        if (metadata) {
            var p = Await(Call(Session, "TryGetMediaPropertiesAsync"), "Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties");
            Output(new { title = Property(p, "Title"), artist = Property(p, "Artist"),
                         artwork = Artwork(Property(p, "Thumbnail")), timeline, playing, available = true });
        } else {
            Output(new { type = "playback", timeline, playing });
        }
    }
    static void Temperature() {
        if (!TemperatureChecked) {
            TemperatureChecked = true;
            foreach (var ns in new [] { "root\\LibreHardwareMonitor", "root\\OpenHardwareMonitor" }) {
                try { var scope = new ManagementScope(ns); scope.Connect(); TemperatureNamespace = ns; break; } catch { }
            }
        }
        double? value = null;
        if (TemperatureNamespace != null) {
            try {
                using (var query = new ManagementObjectSearcher(TemperatureNamespace, "SELECT Name, Value, Parent FROM Sensor WHERE SensorType='Temperature'")) {
                    foreach (ManagementObject sensor in query.Get()) {
                        string parent = Convert.ToString(sensor["Parent"]);
                        string name = Convert.ToString(sensor["Name"]);
                        if (parent.IndexOf("cpu", StringComparison.OrdinalIgnoreCase) >= 0) {
                            double v = Convert.ToDouble(sensor["Value"]);
                            if (v > 0 && v < 150 && (!value.HasValue || v > value)) value = v;
                            if (name.IndexOf("Tctl", StringComparison.OrdinalIgnoreCase) >= 0 || name.IndexOf("Package", StringComparison.OrdinalIgnoreCase) >= 0) { value = v; break; }
                        }
                    }
                }
            } catch { }
        }
        Output(new { type = "cpu_temperature", value = value, source = TemperatureNamespace ?? "unavailable" });
    }
    static int Main() {
        Console.OutputEncoding = new UTF8Encoding(false);
        var commands = new Thread(() => { string line; while ((line = Console.ReadLine()) != null) { if (line == "sensors") Temperature(); } });
        commands.IsBackground = true; commands.Start();
        try {
            var managerType = WinType("Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager");
            Manager = Await(managerType.GetMethod("RequestAsync").Invoke(null, null), managerType.FullName);
            Subscribe(Manager, "CurrentSessionChanged");
            Subscribe(Manager, "SessionsChanged");
            while (true) {
                Changed.WaitOne();
                try { Refresh(); } catch { Output(new { title = "", artist = "", playing = false, available = false }); }
            }
        } catch (Exception e) { Console.Error.WriteLine(e); Output(new { title = "", artist = "", playing = false, available = false }); return 1; }
    }
}
