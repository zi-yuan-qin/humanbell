// Unsent field notes are local to this Windows user. Never attach them to a sync operation.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Windows.Threading;
using Map=System.Collections.Generic.Dictionary<string,object>;

namespace HumanBell {
    internal static class DraftFile {
        static readonly byte[] purpose=Encoding.UTF8.GetBytes("HumanBell local activity drafts v1");
        static string FileName {
            get {
                string root=Environment.GetEnvironmentVariable("HUMANBELL_HOME");
                if(string.IsNullOrEmpty(root))root=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"HumanBell");
                return Path.Combine(root,"activity-drafts.bin");
            }
        }
        internal static Dictionary<string,string> Load(){
            try {
                var path=FileName;
                if(!File.Exists(path) || new FileInfo(path).Length>1048576)return new Dictionary<string,string>();
                var data=ProtectedData.Unprotect(File.ReadAllBytes(path),purpose,DataProtectionScope.CurrentUser);
                return Fields.Serializer().Deserialize<Dictionary<string,string>>(Encoding.UTF8.GetString(data))
                    ??new Dictionary<string,string>();
            } catch { return new Dictionary<string,string>(); }
        }
        internal static bool Store(Dictionary<string,string> values){
            try {
                string path=FileName, temp=path+"."+Guid.NewGuid().ToString("N")+".tmp";
                if(values.Count==0){if(File.Exists(path))File.Delete(path);return true;}
                Directory.CreateDirectory(Path.GetDirectoryName(path));
                var bytes=Encoding.UTF8.GetBytes(Fields.Serializer().Serialize(values));
                var data=ProtectedData.Protect(bytes,purpose,DataProtectionScope.CurrentUser);
                File.WriteAllBytes(temp,data);
                try {
                    if(File.Exists(path))File.Replace(temp,path,null);
                    else File.Move(temp,path);
                } finally { if(File.Exists(temp))File.Delete(temp); }
                return true;
            } catch { return false; }
        }
    }
    internal sealed partial class Widget {
        readonly DispatcherTimer disk=new DispatcherTimer {Interval=TimeSpan.FromMilliseconds(380)};
        bool pendingDisk;
        // The low bit records staged paths. An old 0/1 note defaults to progress.
        static readonly string[] NoteModes={"progress","waiting","question","reply"};
        readonly Dictionary<string,string> noteModes=new Dictionary<string,string>();
        string SavedMode(string key)=>noteModes.TryGetValue(key,out var mode)?mode:"progress";
        void RememberMode(string key) {
            if(drafts.ContainsKey(key))noteModes[key]=dispatch;
            else noteModes.Remove(key);
            DelaySave();
        }
        void RestoreNotes() {
            if(TestMode)return;
            var existing=DraftFile.Load();
            foreach(var pair in existing){
                if(string.IsNullOrEmpty(pair.Value) || pair.Value.Length>8001 || !pair.Key.EndsWith("/activity",StringComparison.Ordinal))continue;
                int flags=pair.Value[0]-'0';
                if(flags<0 || flags>=NoteModes.Length*2)continue;
                if((flags&1)==1)pathDrafts.Add(pair.Key);
                noteModes[pair.Key]=NoteModes[flags/2];
                drafts[pair.Key]=pair.Value.Substring(1);
            }
        }
        void DelaySave() {
            if(TestMode)return;
            pendingDisk=true;
            disk.Stop();disk.Start();
        }
        internal void PersistNotes() {
            disk.Stop();
            if(TestMode || !pendingDisk)return;
            var values=new Dictionary<string,string>();
            foreach(var pair in drafts)
                if(pair.Key.EndsWith("/activity",StringComparison.Ordinal)){
                    int flag=Math.Max(0,Array.IndexOf(NoteModes,SavedMode(pair.Key)))*2+(pathDrafts.Contains(pair.Key)?1:0);
                    values[pair.Key]=((char)('0'+flag)).ToString()+pair.Value;
                }
            if(DraftFile.Store(values))pendingDisk=false;
            else Notice(L("草稿暂时只在内存中。","Draft is in memory only."));
        }
    }
}
