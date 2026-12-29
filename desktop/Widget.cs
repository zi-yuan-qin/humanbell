using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Media;
using System.Reflection;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Animation;
using System.Windows.Threading;
using Map = System.Collections.Generic.Dictionary<string, object>;
using static HumanBell.Design;

namespace HumanBell {
    internal sealed class Preferences {
        public bool Sound {get;set;}
        public bool AutoOpen {get;set;} = true;
        public bool Pinned {get;set;} = true;
        public bool English {get;set;} = false;
        public double X {get;set;} = .966;
        public double Y {get;set;} = .928;
        public string Display {get;set;} = "";
        static string FileName {
            get {
                string root=Environment.GetEnvironmentVariable("HUMANBELL_HOME");
                if(string.IsNullOrEmpty(root)) root=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"HumanBell");
                return Path.Combine(root,"desktop-settings.json");
            }
        }
        internal static Preferences Load() {
            try {
                var prefs=Fields.Serializer().Deserialize<Preferences>(File.ReadAllText(FileName));
                if(prefs!=null && prefs.X>=0 && prefs.Y>=0 && prefs.X<=1 && prefs.Y<=1) return prefs;
            } catch { }
            return new Preferences {English= !CultureInfo.CurrentUICulture.Name.StartsWith("zh")};
        }
        internal bool Save() {
            try {
                Directory.CreateDirectory(Path.GetDirectoryName(FileName));
                File.WriteAllText(FileName,Fields.Serializer().Serialize(this));
                return true;
            } catch { return false; }
        }
    }

    internal enum Page { Bell, Inbox, Log, Plan, Settings }

    // The view is independent of a Windows handle. The same WPF visual tree can be
    // measured and rendered to a bitmap in the test program without opening a window.
    internal sealed partial class Widget : Grid {
        internal readonly Preferences Pref;
        internal Action OnDrag=()=>{}, OnHide=()=>{}, OnExit=()=>{}, OnPref=()=>{}, OnLayout=()=>{};
        internal Action<Map> Send = _=>{};
        internal Page Current=Page.Bell;
        internal int Pending => calls.Count(c=>c.Waiting());
        internal int Unread => unread.Count;
        internal bool Connected {get;private set;}
        internal double AvailableHeight=805;
        internal double AvailableWidth=440;
        internal bool TestMode=false;
        internal string L(string zh,string en) => Pref.English?en:zh;
        Map[] calls=Array.Empty<Map>(),plans=Array.Empty<Map>();
        string chosen="",selectedPlan="",block="",confirm="",problem="";
        readonly Dictionary<string,string> drafts=new Dictionary<string,string>();
        readonly HashSet<string> unread=new HashSet<string>();
        bool busy, initial=true, measuring;
        Image icon;
        TextBox editor;
        Button submit;
        Border toast;
        ScrollViewer scroll;
        string shownKey="",liveId="";
        readonly DispatcherTimer toastTimer=new DispatcherTimer { Interval=TimeSpan.FromMilliseconds(2900) };
        internal Widget(Preferences preferences) {
            Pref=preferences;
            AllowDrop=true;
            PreviewDragEnter+=(s,e)=>{if(e.Data.GetDataPresent(DataFormats.FileDrop))OfferPaths(e);};
            PreviewDragOver+=(s,e)=>{if(e.Data.GetDataPresent(DataFormats.FileDrop))OfferPaths(e);};
            PreviewDrop+=(s,e)=>{if(e.Data.GetDataPresent(DataFormats.FileDrop))OfferPaths(e);};
            UseLayoutRounding=true;
            SnapsToDevicePixels=true;
            TextOptions.SetTextRenderingMode(this, TextRenderingMode.Grayscale);
            disk.Tick+=(s,e)=>PersistNotes();
            toastTimer.Tick+=(a,b)=>{toastTimer.Stop(); if(toast!=null)toast.Visibility=Visibility.Collapsed;};
            PreviewKeyDown+=(a,e)=>{
                if (e.Key==Key.Escape) {
                    e.Handled=true;
                    if (Current==Page.Inbox && (confirm!="" || block!="" || composing || expanded))ReturnToQuestion();
                    else if(confirm!=""){confirm="";Redraw();}
                    else if (Current==Page.Plan) Go(Page.Log);
                    else if (Current==Page.Settings) Go(Page.Log);
                    else Go(Page.Bell);
                }
            };
            dismiss.Tick+=(s,e)=>{
                dismiss.Stop();
                if(greeting=="" && (IsMouseOver || composing || expanded || confirm!="" || editor?.IsKeyboardFocusWithin==true || !string.IsNullOrWhiteSpace(editor?.Text))) {
                    if(!composing && !expanded && confirm=="") Tuck(7);
                    return;
                }
                if(Current==Page.Inbox && greeting=="" && Primary().S("receipt")!="")unread.Add(Primary().S("id"));
                Go(Page.Bell);
            };
            Redraw();
        }
        internal Map Primary() {
            var pin=calls.FirstOrDefault(c=>c.S("id")==chosen);
            return pin ?? calls.FirstOrDefault(c=>c.Waiting() && c.S("phase")=="assisted" && unread.Contains(c.S("id"))) ??
                calls.FirstOrDefault(c=>c.S("status")=="offered") ??
                calls.FirstOrDefault(c=>c.Waiting()) ??
                calls.FirstOrDefault(c=>unread.Contains(c.S("id"))) ??
                calls.FirstOrDefault(c=>c.S("status")=="snoozed") ??
                calls.FirstOrDefault(c=>c.Field() && c.S("status")=="replied" && c.S("receipt")=="");
        }
        internal void Go(Page page,string id="") {
            ResetField();dismiss.Stop(); greeting="";expanded=composing=false;
            confirm=block="";
            if (page==Page.Inbox) {
                chosen=id;
                if (chosen=="") chosen=Primary().S("id");
                unread.Remove(chosen);
            }
            if (page==Page.Plan) selectedPlan=id;
            if (page==Page.Bell) chosen="";
            Current=page;
            Redraw();
        }
        void Notice(string msg) {
            if(toast==null || Current==Page.Bell) return;
            toast.Child=T(msg,13,White,true);
            toast.Visibility=Visibility.Visible;
            toastTimer.Stop();
            if(!TestMode)toastTimer.Start();
        }
        internal void Notify(string msg)=>Notice(msg);
        void CopyMessage(string text) =>
            Copy(text,Notice,L("已复制。","Copied."),L("剪贴板忙，请稍后再试。","Clipboard busy. Try again."));
        void Save() {
            bool saved=TestMode || Pref.Save();
            OnPref();
            Redraw();
            if(!saved) Notice(L("本次已生效，暂时无法保存偏好。","Active for now. Could not save preferences."));
        }
        internal void ChangeSound() {Pref.Sound=!Pref.Sound;Save();}
        internal void ChangePin() {Pref.Pinned=!Pref.Pinned;Save();}
        void Emit(Map op) {
            if(busy || !Connected) {Notice(L("正在连接，请稍候。","Please wait for the connection.")); return;}
            busy=true;
            if(submit!=null)submit.IsEnabled=false;
            if(editor!=null)editor.IsReadOnly=true;
            Send(op);
        }
        void Act(Map c,string operation,string value="") {
            Emit(new Map {{"op","act"},{"id",c.S("id")},{"revision",c.Get("revision")},
                {"event",operation},{"value",value}});
        }
        internal void Accept(Map op,Map snapshot) {
            if(op!=null || !snapshot.Flag("ok"))busy=false;
            if(!snapshot.Flag("ok")) {
                var code=snapshot.S("error");
                if(code=="missing_engine" || code=="disconnected" || code=="storage") {
                    Connected=false;
                    problem=code=="missing_engine"
                        ?L("请把 HumanBell.exe 放回同一目录。","Place HumanBell.exe next to this app.")
                        :L("连接中断，正在重新连接。未确认的回复请核对记录。","Reconnecting. Check history for unconfirmed replies.");
                    if(Current==Page.Bell && initial)Current=Page.Inbox;
                }
                confirm="";
                Redraw();
                if(Connected) Notice(code=="need_outcome"?L("请写下实际结果或发现。","Share the actual outcome."):
                    code=="log_full"?L("记录已满，仍可以交结果。","Log full. You can still deliver."):
                    code=="stale" || code=="closed" || code=="missing"
                    ?L("这条请求已变化，已重新同步。","This request changed. Refreshing.")
                    :L("没有提交，请检查内容或刷新后重试。","Not sent. Check the input and retry."));
                return;
            }
            bool first=initial;
            initial=false;Connected=true;problem="";
            if(first)RestoreNotes();
            var before=calls;
            calls=snapshot.Rows("calls").ToArray();
            plans=snapshot.Rows("projects").ToArray();
            var help=calls.Where(c=>c.Waiting() && c.S("phase")=="assisted" &&
                before.Any(p=>p.S("id")==c.S("id") && p.S("phase")!="assisted")).ToList();
            var arrived=calls.Where(c=>c.Waiting() && !(first && c.Field() && c.S("status")=="started") && !before.Any(p=>p.S("id")==c.S("id") && p.Waiting())).ToList();
            var receipts=calls.Where(c=>c.S("receipt")!="" && before.Any(p=>p.S("id")==c.S("id") && p.S("receipt")=="")).ToList();
            foreach(var c in help)if(Current!=Page.Inbox || chosen!=c.S("id") || composing || expanded)unread.Add(c.S("id"));
            foreach(var c in receipts) if(Current!=Page.Inbox || chosen!=c.S("id")) unread.Add(c.S("id"));
            unread.RemoveWhere(id=>!calls.Any(c=>c.S("id")==id));
            bool purge=false;
            if(op!=null && op.S("event") is "progress" or "waiting" or "question" or "reply")
                purge=drafts.Remove(op.S("id")+"/activity");
            foreach(var key in drafts.Keys.ToList())
                if(!calls.Any(c=>c.Active() && key.StartsWith(c.S("id")+"/",StringComparison.Ordinal))){
                    drafts.Remove(key);purge=true;
                }
            if(purge){pendingDisk=true;PersistNotes();}
            pathDrafts.RemoveWhere(key=>!drafts.ContainsKey(key));
            foreach(var key in noteModes.Keys.Where(k=>!drafts.ContainsKey(k)).ToArray())noteModes.Remove(key);
            bool typing=editor!=null && (editor.IsKeyboardFocusWithin || !string.IsNullOrWhiteSpace(editor.Text));
            bool shouldRing=op==null && (arrived.Count>0 || receipts.Count>0 || help.Count>0);
            if(op!=null) {
                var code=op.S("event");
                var id=op.S("id");
                ResetField();dismiss.Stop(); greeting=""; expanded=composing=false;
                confirm=block="";
                if(op.S("op")=="forget_project") {Current=Page.Log;selectedPlan="";}
                else if(code!="") {
                    if(code=="forget") { chosen=""; Current=Page.Log; }
                    else if(code=="snooze") { chosen=""; Current=Pending>0?Page.Inbox:Page.Bell; }
                    else { chosen=id;Current=Page.Inbox; }
                }
            } else if (help.Count>0 && Pref.AutoOpen && !typing && !busy && confirm=="" && !composing && !expanded &&
                    (Current==Page.Bell || (Current==Page.Inbox && (greeting!="" || chosen==help[0].S("id"))))) {
                ResetField();Current=Page.Inbox;greeting="";chosen=help[0].S("id");unread.Remove(chosen);
            } else if (arrived.Count>0 && Pref.AutoOpen && !typing && !busy && confirm=="" &&
                    (Current==Page.Bell || (Current==Page.Inbox && !before.Any(c=>c.S("id")==chosen && c.Waiting())))) {
                ResetField();greeting="";expanded=composing=false;
                Current=Page.Inbox;chosen=arrived[0].S("id");block="";
            } else if ((Current==Page.Bell || (Current==Page.Inbox && greeting!="")) && Pref.AutoOpen && receipts.Count>0) {
                greeting="";expanded=composing=false;
                Current=Page.Inbox;chosen=receipts[0].S("id"); unread.Remove(chosen);
            }
            if(Current==Page.Inbox && !calls.Any(c=>c.S("id")==chosen)) chosen="";
            if(Current==Page.Inbox && chosen!="" && op==null && greeting=="" &&
                before.Any(c=>c.S("id")==chosen && c.Waiting()) &&
                !calls.Any(c=>c.S("id")==chosen && c.Waiting())) {
                if(!calls.Any(c=>c.S("id")==chosen && c.S("receipt")!="")) {Go(Page.Bell);return;}
            }
            if(Current==Page.Plan && !plans.Any(p=>p.S("id")==selectedPlan))Current=Page.Log;
            Redraw();
            if(op!=null && calls.Any(c=>c.Field() && c.S("id")==op.S("id")) &&
                    (op.S("event") is "progress" or "waiting" or "question" or "start" or "reply")){
                Flash(op.S("event") switch {
                    "progress"=>L("进展已发，任务继续。","Update sent. Still open."),
                    "waiting"=>L("记下了，等对方回信。","Noted. Waiting on them."),
                    "question"=>L("已把问题交给 AI。","Question sent to AI."),
                    "start"=>L("回来找我就好。","Here when you return."),
                    _=>L("结果已交回。","Outcome sent.")
                });
            } else if(op!=null && (op.S("event") is "reply" or "block" or "decline")) {
                if(op.S("event")=="decline") Flash(L("好，先放下。","Passed."));
                else if(op.S("event")=="block")Flash(L("收到。","Got it."));
                else Flash(L("已回复。","Reply sent."));
            } else if(shouldRing && !TestMode) {
                Ring(!first);
                if(Current==Page.Inbox && !typing && !expanded && !composing) Tuck(receipts.Count>0?10:18);
            }
        }
        void Ring(bool sound) {
            if(Pref.Sound && sound) {
                try {
                    var player=new SoundPlayer(Assembly.GetExecutingAssembly().GetManifestResourceStream("ding.wav"));
                    player.Play();
                } catch { }
            }
            Motion(50,7,8,9,10,11,12,0);
        }
        internal void Redraw() {
            if(measuring)return;
            measuring=true;
            try {
                int cursor=editor?.SelectionStart??0, selected=editor?.SelectionLength??0;
                string previousKey=shownKey;
                bool wasEditing=editor?.IsKeyboardFocusWithin==true;
                double offset=scroll?.VerticalOffset??0;
                var was=liveId;
                editor=null;submit=null;icon=null;scroll=null;toast=null;shownKey="";
                Children.Clear();
                if(Current==Page.Bell || Current==Page.Inbox) {
                    var focus=Primary();
                    liveId=Current+"-"+focus.S("id")+"-"+greeting;
                    MakeBubble(focus,liveId!=was);
                    if(was==liveId && offset>0 && previousKey==shownKey)scroll?.ScrollToVerticalOffset(offset);
                    if(wasEditing && editor!=null && previousKey==shownKey) {
                        editor.Focus();editor.Select(Math.Min(cursor,editor.Text.Length),selected);
                    }
                } else {
                    Width=Math.Max(268,Math.Min(346,AvailableWidth-8));
                    Height=double.NaN;
                    var header=Header();
                    FrameworkElement body;
                    var focus=Primary();
                    liveId=Current+"-"+(Current==Page.Inbox?focus.S("id"):selectedPlan);
                    switch(Current) {
                        case Page.Log:body=History(); break;
                        case Page.Plan:body=Plan(); break;
                        case Page.Settings:body=Settings(); break;
                        default:body=History();break;
                    }
                    if(!Connected && problem!="")
                        body=Stack(Box(T(problem,13,Red),Peach,10,10,8).Gap(0,0,0,12),body);
                    scroll=new ScrollViewer {Content=body.Gap(0,15,15,14),MaxHeight=Math.Max(125,Math.Min(375,AvailableHeight-128)),
                        VerticalScrollBarVisibility=ScrollBarVisibility.Auto,HorizontalScrollBarVisibility=ScrollBarVisibility.Disabled,
                        PanningMode=PanningMode.VerticalOnly,Focusable=false};
                    var panel=Stack(header,scroll);
                    var card=Box(panel,Paper,21,0,0,Line).Gap(10,13,13,16);
                    card.Effect=Shadow(4,16,.23);
                    Children.Add(card);
                    toast=Box(null,Ink,13,15,10).Gap(0,27,27,25);
                    toast.VerticalAlignment=VerticalAlignment.Bottom;
                    toast.HorizontalAlignment=HorizontalAlignment.Center;
                    toast.Visibility=Visibility.Collapsed;
                    toast.IsHitTestVisible=false;
                    Children.Add(toast);
                    if(was==liveId && offset>0 && previousKey==shownKey) scroll.ScrollToVerticalOffset(offset);
                    if(wasEditing && editor!=null && previousKey==shownKey) {
                        editor.Focus();editor.Select(Math.Min(cursor,editor.Text.Length),selected);
                    }
                }
                OnLayout();
            } finally {measuring=false;}
        }
        void DragArea(FrameworkElement obj,Action tap=null) {
            obj.Cursor=tap==null?Cursors.SizeAll:Cursors.Hand;
            Point start=new Point();bool held=false;
            obj.MouseLeftButtonDown+=(s,e)=> {
                start=e.GetPosition(this);held=true;obj.CaptureMouse();e.Handled=true;
            };
            obj.MouseMove+=(s,e)=> {
                if(!held || e.LeftButton!=MouseButtonState.Pressed)return;
                if((e.GetPosition(this)-start).Length<5)return;
                held=false;obj.ReleaseMouseCapture();OnDrag();
            };
            obj.MouseLeftButtonUp+=(s,e)=>{
                if(!held)return;
                held=false;obj.ReleaseMouseCapture();e.Handled=true;tap?.Invoke();
            };
            obj.LostMouseCapture+=(s,e)=>held=false;
        }
        FrameworkElement Header() {
            var h=new Grid {Height=51, Background=Brushes.Transparent};
            icon=Mascot(29);
            string name=Current switch {Page.Settings=>L("设置","Settings"),Page.Log=>L("接力记录","History"),Page.Plan=>L("项目进度","Project"),_=>"HumanBell"};
            var word=Short(name,16,Light,true).Gap(0,7);
            var mark=Row(icon,word);
            var area=new Grid {Background=Brushes.Transparent};
            mark.HorizontalAlignment=HorizontalAlignment.Left;area.Children.Add(mark);DragArea(area);
            var group=new StackPanel {Orientation=Orientation.Horizontal};
            if(Current==Page.Log) {
                group.Children.Add(Glyph(L("设置","Settings"),"M2,6 H8 M14,6 H22 M2,17 H11 M17,17 H22 M11,3 A3,3 0 1 1 10.99,3 M14,14 A3,3 0 1 1 13.99,14",()=>Go(Page.Settings)));
            } else {
                group.Children.Add(ButtonText(L("记录","History"),()=>Go(Page.Log),"ghost",13));
            }
            group.Children.Add(Glyph(L("收成铃铛","Collapse"),"M3,8 L11,15 L19,8",()=>Go(Page.Bell)));
            h.Children.Add(Pair(area,group).Gap(0,17,12));
            return h;
        }
    }
}
