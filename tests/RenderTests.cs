// No Window, WebView, screen capture or input devices. Each PNG is an in-memory
// rendering of the WPF visual, using synthetic handoffs from a clean test inbox.
using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using Map = System.Collections.Generic.Dictionary<string,object>;

namespace HumanBell {
    internal sealed partial class Widget {
        internal void HideBellForTest(bool hide) {icon.Visibility=hide?Visibility.Hidden:Visibility.Visible;}
        internal void PoseForTest(int n) {icon.Source=Design.Pose(n);}
        internal void DetailsForTest() {expanded=true;Redraw();}
        internal void ComposeForTest(string text="") {Write(Primary());editor.Text=text;}
        internal void BackForTest()=>ReturnToQuestion();
        internal string DraftForTest()=>editor?.Text;
    }
    internal static class RenderTests {
        static void Check(bool v,string msg) {if(!v)throw new InvalidOperationException(msg);}
        static void Frame(Widget w,string folder,string name,double scale=1.5) {
            var size=new Size(w.AvailableWidth,w.AvailableHeight);
            w.Measure(size);
            w.Arrange(new Rect(w.DesiredSize));
            w.UpdateLayout();
            Check(w.ActualHeight>30 && w.ActualHeight<=size.Height && w.ActualWidth<=size.Width,"Wrong dimensions");
            var rt=new RenderTargetBitmap((int)Math.Ceiling(w.ActualWidth*scale),
                (int)Math.Ceiling(w.ActualHeight*scale),96*scale,96*scale,PixelFormats.Pbgra32);
            rt.Render(w);
            var encoder=new PngBitmapEncoder();
            encoder.Frames.Add(BitmapFrame.Create(rt));
            using(var stream=File.Create(Path.Combine(folder,name+".png")))encoder.Save(stream);
            Console.WriteLine(name+" "+w.ActualWidth+" x "+w.ActualHeight);
        }
        static void Layer(Widget w,string folder,string name) {
            w.HideBellForTest(true);
            Frame(w,folder,"msg-"+name,3);
            w.HideBellForTest(false);
        }
        static int ChannelTest(string folder) {
            string db=Environment.GetEnvironmentVariable("HUMANBELL_HOME");
            Check(!string.IsNullOrEmpty(db) && Path.GetFullPath(db)==Path.GetFullPath(Path.Combine(folder,"isolated")),"Use an isolated test store.");
            var done=new AutoResetEvent(false);bool failed=false;
            var channel=new Channel((op,state)=>{
                if(!state.Flag("ok")) {failed=true;done.Set();return;}
                lock(done) {
                    Console.WriteLine(Fields.Serializer().Serialize(state));
                    Console.Out.Flush();
                }
            });
            channel.Start();
            string input;
            while(!failed && (input=Console.ReadLine())!=null && input!="quit") {
                channel.Send(Fields.Serializer().Deserialize<Map>(input));
            }
            channel.Dispose();
            return failed?1:0;
        }
        [STAThread] public static int Main(string[] args) {
            Console.OutputEncoding=new UTF8Encoding(false);
            Console.InputEncoding=new UTF8Encoding(false);
            var path=Path.GetFullPath(args[0]);
            if(args.Length>1 && args[1]=="--transport")return ChannelTest(path);
            var json=Fields.Serializer();
            Func<string,Map> load=n=>json.Deserialize<Map>(File.ReadAllText(Path.Combine(path,n+".json")));
            var app=new Application();
            var w=new Widget(new Preferences()) {TestMode=true};
            w.Accept(null,load("empty"));
            Check(w.Current==Page.Bell && w.Pending==0 && w.Connected,"The widget must start quietly.");
            Frame(w,path,"bell");
            w.Go(Page.Inbox);
            Frame(w,path,"idle");
            w.Go(Page.Bell);
            var live=load("call");
            w.Accept(null,live);
            Check(w.Pending==1 && w.Current==Page.Inbox,"New call did not expand");
            Frame(w,path,"call");
            var id=w.Primary().S("id");
            var pid=w.Primary().S("project_id");
            w.Go(Page.Bell);
            Frame(w,path,"badge");
            w.Go(Page.Inbox);
            w.Accept(new Map{{"op","act"},{"event","shrink"},{"id",id}},load("tiny"));
            Check(w.Primary().S("mode")=="tiny","Did not update step");
            Frame(w,path,"tiny");
            w.Accept(new Map{{"op","act"},{"event","reply"},{"id",id}},load("reply"));
            Frame(w,path,"reply");
            w.Go(Page.Bell);
            w.Accept(null,load("receipt"));
            Check(w.Current==Page.Inbox && w.Primary().S("receipt")!="","Lost receipt");
            Frame(w,path,"receipt");
            w.Go(Page.Plan,pid);
            Frame(w,path,"project");
            w.Go(Page.Log);
            Frame(w,path,"history");
            w.Go(Page.Settings);
            Frame(w,path,"settings");
            w.Pref.AutoOpen=false;
            w.Go(Page.Bell);
            w.Accept(null,load("long"));
            Check(w.Current==Page.Bell && w.Pending==1,"Ignored quiet mode");
            w.AvailableWidth=346; w.AvailableHeight=574;
            w.Go(Page.Inbox);
            Frame(w,path,"limit");
            w.Pref.English=true;
            w.AvailableWidth=778;w.AvailableHeight=769;
            w.Accept(null,load("english"));
            w.Go(Page.Inbox);
            Frame(w,path,"english");
            w.Pref.English=false;w.Pref.AutoOpen=true;
            w.AvailableWidth=1536;w.AvailableHeight=792;
            w.Go(Page.Bell);
            w.Accept(null,load("short"));
            Check(w.Pending==1 && w.Current==Page.Inbox,"Missing short request");
            Frame(w,path,"short");
            Layer(w,path,"short");
            Check(w.ActualHeight<125 && w.ActualWidth<340,"Oversize bubble");
            var simple=w.DesiredSize;
            var bounds=new Rect(-1690,-30,1536,792);
            foreach(double x in new[]{0,.05,.42,.5,.88,1})
            foreach(double y in new[]{0,.22,.51,.75,.95,1}) {
                var pref=new Preferences {X=x,Y=y};
                var a=Host.Anchor(bounds,new Size(64,64),pref);
                var b=Host.Anchor(bounds,simple,pref);
                Check(Math.Abs(a.X-b.X-(x<.5?0:simple.Width-64))<.01 &&
                    Math.Abs(a.Y-b.Y-(y<.5?0:simple.Height-64))<.01,"Drifting bell");
                Check(bounds.Contains(new Rect(b,simple)),"Off-screen question");
            }
            w.Pref.X=.01;w.Pref.Y=.05;w.Reposition();
            Frame(w,path,"left");
            w.Pref.X=.99;w.Pref.Y=.92;w.Reposition();
            w.DetailsForTest();
            Frame(w,path,"details");
            w.ComposeForTest();
            Frame(w,path,"compose");
            w.ComposeForTest("留下来，但小声一点。");
            Frame(w,path,"draft");
            w.BackForTest();
            Frame(w,path,"back");
            Check(w.DesiredSize==simple,"Back to choices failed");
            w.Go(Page.Bell);
            int sent=0;
            w.Send=msg=>sent++;
            w.Stage(w.Primary(),new[]{@"D:\示例\片头.mp4"});
            Check(sent==0 && w.DraftForTest().Contains("片头.mp4"),"Unexpected submission or missing path.");
            Frame(w,path,"drop");
            w.Accept(new Map{{"op","act"},{"event","reply"},{"id",w.Primary().S("id")}},load("picked"));
            Frame(w,path,"sent");
            Layer(w,path,"sent");
            w.Accept(null,load("done"));
            Frame(w,path,"done");
            Layer(w,path,"done");
            w.Go(Page.Bell);w.Accept(null,load("free"));
            Frame(w,path,"free");
            w.Pref.English=true;w.Go(Page.Bell);
            w.Accept(null,load("brief_en"));
            Frame(w,path,"brief_en");
            Layer(w,path,"brief_en");
            w.Pref.English=false;w.Go(Page.Bell);w.Accept(null,load("empty"));
            for(int i=0;i<16;i++){
                w.PoseForTest(i);Frame(w,path,"pose"+i,3);
            }
            Console.WriteLine("Frame checks passed.");
            return 0;
        }
    }
}
