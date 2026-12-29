using System;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Windows;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Threading;
using Forms=System.Windows.Forms;
using Map = System.Collections.Generic.Dictionary<string, object>;

[assembly:AssemblyTitle("HumanBell · Desktop")]
[assembly:AssemblyProduct("HumanBell")]
[assembly:AssemblyDescription("Real-world work for humans, context and follow-through for agents.")]
[assembly:AssemblyCompany("HumanBell")]
[assembly:AssemblyVersion("1.2.0.0")]
[assembly:AssemblyFileVersion("1.2.0.0")]

namespace HumanBell {
    internal sealed class Host : Window {
        readonly Preferences prefs=Preferences.Load();
        readonly Widget widget;
        readonly Channel channel;
        readonly Forms.NotifyIcon tray;
        bool closed, queued, dragging;
        bool welcome=Environment.GetCommandLineArgs().Contains("--hello");
        internal Host() {
            Title="HumanBell";
            WindowStyle=WindowStyle.None;
            AllowsTransparency=true;Background=Brushes.Transparent;
            ShowInTaskbar=false;
            ShowActivated=false;
            Topmost=prefs.Pinned;
            SizeToContent=SizeToContent.WidthAndHeight;
            ResizeMode=ResizeMode.NoResize; WindowStartupLocation=WindowStartupLocation.Manual;
            Left=SystemParameters.WorkArea.Right-120;Top=SystemParameters.WorkArea.Bottom-140;
            widget=new Widget(prefs);
            Content=widget;
            tray=new Forms.NotifyIcon {
                Icon=System.Drawing.Icon.ExtractAssociatedIcon(Assembly.GetExecutingAssembly().Location),
                Text="HumanBell",Visible=true
            };
            tray.MouseClick+=(s,e)=>{if(e.Button==Forms.MouseButtons.Left)Reveal();};
            widget.OnDrag=MoveWidget;
            widget.OnPref=()=>{Topmost=prefs.Pinned;RefreshTray();};
            widget.OnHide=Hide;widget.OnExit=Close;widget.OnLayout=PlaceSoon;
            channel=new Channel((op,data)=>{
                if(!closed && !Dispatcher.HasShutdownStarted)
                    Dispatcher.BeginInvoke(new Action(()=>Receive(op,data)));
            });
            widget.Send=channel.Send;
            SizeChanged+=(s,e)=>PlaceSoon();
            SourceInitialized+=(s,e)=>{Place();channel.Start();};
            DpiChanged+=(s,e)=>PlaceSoon();
            Microsoft.Win32.SystemEvents.DisplaySettingsChanged+=OnDisplayChanged;
            RefreshTray();
        }
        void OnDisplayChanged(object sender,EventArgs args) {
            if(!closed)Dispatcher.BeginInvoke(new Action(PlaceSoon));
        }
        void RefreshTray() {
            var previous=tray.ContextMenuStrip;
            var menu=new Forms.ContextMenuStrip();
            menu.Items.Add(widget.L("打开收件箱","Open inbox"),null,(s,e)=>Reveal());
            menu.Items.Add(widget.L("桌面铃铛","Show bell"),null,(s,e)=>Reveal(Page.Bell));
            menu.Items.Add(widget.L("项目和接力记录","Projects & history"),null,(s,e)=>Reveal(Page.Log));
            menu.Items.Add(widget.L("设置","Settings"),null,(s,e)=>Reveal(Page.Settings));
            menu.Items.Add(new Forms.ToolStripSeparator());
            menu.Items.Add(widget.L("退出 HumanBell","Exit HumanBell"),null,(s,e)=>Close());
            tray.ContextMenuStrip=menu;previous?.Dispose();
        }
        internal void Reveal(Page page=Page.Inbox) {
            if(closed)return;
            widget.Go(page);
            if(!IsVisible)Show();
            PlaceSoon();
            Activate(); // user explicitly opened the tray item or shortcut
        }
        void Receive(Map op,Map data) {
            if(closed)return;
            int old=widget.Pending+widget.Unread;
            widget.Accept(op,data);
            int count=widget.Pending+widget.Unread;
            if(welcome && widget.Connected) {
                welcome=false;
                if(count==0 && widget.Current==Page.Bell)widget.Flash(widget.L("我在。","Hi."));
            }
            tray.Text=count>0?"HumanBell · "+count+widget.L(" 条接力"," updates"):"HumanBell";
            if(!IsVisible && count>old && widget.Pref.AutoOpen) {
                ShowActivated=false; Show();
            }
        }
        // Convert the work area of the display holding the bubble into WPF units.
        Rect WorkArea(bool byWindow=false) {
            var screen=byWindow?Forms.Screen.FromHandle(new WindowInteropHelper(this).Handle):
                Forms.Screen.AllScreens.FirstOrDefault(s=>s.DeviceName==prefs.Display)??Forms.Screen.PrimaryScreen;
            var pos=screen.WorkingArea;
            var tf=PresentationSource.FromVisual(this)?.CompositionTarget?.TransformFromDevice??Matrix.Identity;
            return new Rect(tf.Transform(new System.Windows.Point(pos.Left,pos.Top)),
                tf.Transform(new System.Windows.Point(pos.Right,pos.Bottom)));
        }
        void MoveWidget() {
            dragging=true;
            try {DragMove();}catch(InvalidOperationException){}
            finally {dragging=false;}
            var area=WorkArea(true);
            prefs.Display=Forms.Screen.FromHandle(new WindowInteropHelper(this).Handle).DeviceName;
            var bell=Widget.Footprint;
            prefs.X=Bound((Left-area.Left+(widget.LeftHand?0:ActualWidth-bell))/Math.Max(1,area.Width-bell));
            prefs.Y=Bound((Top-area.Top+(widget.High?0:ActualHeight-bell))/Math.Max(1,area.Height-bell));
            prefs.Save();
            widget.Reposition();
            PlaceSoon();
        }
        static double Bound(double v)=>Math.Min(1,Math.Max(0,v));
        void PlaceSoon() {
            if(queued || closed || dragging)return;
            queued=true;
            Dispatcher.BeginInvoke(DispatcherPriority.Loaded,new Action(()=>{queued=false;Place();}));
        }
        void Place() {
            if(closed || dragging)return;
            var area=WorkArea();
            if(Math.Abs(widget.AvailableWidth-area.Width)>1 || Math.Abs(widget.AvailableHeight-area.Height)>1) {
                widget.AvailableWidth=area.Width;widget.AvailableHeight=area.Height;widget.Redraw();
            }
            widget.Measure(new System.Windows.Size(area.Width,area.Height));
            var origin=Anchor(area,widget.DesiredSize,prefs);
            Left=origin.X;Top=origin.Y;
        }
        // Keep the eyes still when a bubble opens, wraps, or closes.
        internal static Point Anchor(Rect area, Size size, Preferences p) {
            double side=Widget.Footprint;
            double x=area.Left+Math.Round(p.X*Math.Max(0,area.Width-side));
            double y=area.Top+Math.Round(p.Y*Math.Max(0,area.Height-side));
            if(p.X>=.5)x-=size.Width-side;
            if(p.Y>=.5)y-=size.Height-side;
            return new Point(Math.Max(area.Left,Math.Min(area.Right-size.Width,x)),
                Math.Max(area.Top,Math.Min(area.Bottom-size.Height,y)));
        }
        protected override void OnClosed(EventArgs e) {
            closed=true;
            Microsoft.Win32.SystemEvents.DisplaySettingsChanged-=OnDisplayChanged;
            tray.Visible=false; tray.Dispose();
            widget.PersistNotes();
            channel.Dispose();
            base.OnClosed(e);
        }
    }

    internal static class App {
        [STAThread] public static int Main() {
            string root=Environment.GetEnvironmentVariable("HUMANBELL_HOME")??"user";
            string token;
            using(var h=SHA256.Create())token=BitConverter.ToString(h.ComputeHash(Encoding.UTF8.GetBytes(root))).Substring(0,14);
            var name=@"Local\HumanBell.Desktop."+token;
            using(var mutex=new Mutex(true,name,out bool first))
            using(var show=new EventWaitHandle(false,EventResetMode.AutoReset,name+".Show")) {
                if(!first) {show.Set();return 0;}
                var app=new Application {ShutdownMode=ShutdownMode.OnMainWindowClose};
                var host=new Host();
                var handle=ThreadPool.RegisterWaitForSingleObject(show,(s,t)=>{
                    if(!app.Dispatcher.HasShutdownStarted)
                        app.Dispatcher.BeginInvoke(new Action(()=>host.Reveal()));
                }, null,Timeout.Infinite,false);
                try {return app.Run(host);}
                finally {handle.Unregister(null);mutex.ReleaseMutex();}
            }
        }
    }
}
