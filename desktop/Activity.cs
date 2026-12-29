// An assignment is a conversation with a real-world outcome, never a row of answers.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using Map=System.Collections.Generic.Dictionary<string,object>;
using static HumanBell.Design;

namespace HumanBell {
    internal sealed partial class Widget {
        string fieldView="", dispatch="progress";
        const string Coral="#FFA16D";
        internal string StageName(Map c) => c.S("phase") switch {
            "working"=>L("进行中","In progress"),
            "waiting_external"=>L("等对方回复","Waiting on them"),
            "needs_help"=>L("等 AI 帮忙","Waiting for AI"),
            "assisted"=>L("AI 来信","AI responded"),
            "delivered"=>L("已交回","Delivered"),
            "returned"=>L("收到成果","Result ready"),
            _=>L("待出发","To do")
        };
        static string JournalKey(Map c)=>c.S("id")+"/activity";
        void ResetField() {fieldView="";dispatch="progress";}
        internal void FieldPage(string name) {
            dismiss.Stop();
            fieldView=name;expanded=name!="";composing=name=="write";block=confirm="";
            Redraw();
        }
        internal void WriteNote(Map c, string mode=null) {
            var key=JournalKey(c);
            dispatch=mode??SavedMode(key);
            if(mode!=null && drafts.ContainsKey(key))RememberMode(key);
            FieldPage("write");
            if(editor!=null){editor.Focus();editor.CaretIndex=editor.Text.Length;}
        }
        string RecordLabel(string value)=>value switch {
            "waiting"=>L("等回复","Waiting"),
            "question"=>L("求助","Help"),
            "reply"=>L("交结果","Deliver"),
            "advice"=>L("AI 建议","AI tip"),
            _=>L("进展","Update")
        };
        string PromptFor(Map c)=>dispatch switch {
            "waiting"=>L("正等谁，等什么消息？","Whose reply are you waiting for?"),
            "question"=>L("遇到什么情况？需要 AI 做什么？","What happened? How can the agent help?"),
            "reply"=>c.Step().S("expect"),
            _=>L("现场有什么新情况？","What did you learn so far?")
        };
        Button Tab(string label,bool active,Action tap) {
            var t=T(label,12.7,active?Ink:Snow,true);
            t.TextAlignment=TextAlignment.Center;
            var b=Clickable(t,label,tap,active?Coral:Smoke,active?"#FFBE98":"#505153",13,null,8,3);
            b.MinHeight=29;b.ToolTip=label;return b;
        }
        FrameworkElement GuideLink(string label,Action tap,bool primary=false){
            var t=T(label,13.5,primary?Ink:Snow,true);
            var b=Clickable(t,label,tap,primary?Snow:Smoke,primary?"#FFC399":"#535659",15,null,11,4);
            b.MinHeight=32;return b;
        }
        FrameworkElement Subhead(string title,Action nav=null) =>
            LineTop(title,nav??ReturnToQuestion,"back",L("返回","Back"));
        FrameworkElement PreviewLine(string message,string tone=Fog) {
            var line=T(message,13.5,tone);
            line.MaxWidth=bodyLimit;line.MaxHeight=41;
            line.TextTrimming=TextTrimming.CharacterEllipsis;
            if(message.Length>18)line.ToolTip=message;
            return line;
        }
        FrameworkElement Summary(Map c) {
            var title=LineTop(c.Step().S("action"),()=>FieldPage("info"));
            var log=c.Rows("updates").LastOrDefault();
            var key=JournalKey(c);
            bool draft=drafts.ContainsKey(key);
            var line=c.Step().S("expect");
            if(log!=null)line=log.S("event")=="advice"?L("AI 建议 · ","AI · ")+log.S("text"):
                StageName(c)+"  ·  "+log.S("text");
            else if(c.S("phase")=="working")line=StageName(c)+"  ·  "+line;
            var context=PreviewLine(line,log!=null?Coral:Fog);
            context.Cursor=Cursors.Hand;
            context.MouseLeftButtonUp+=(s,e)=>{e.Handled=true;FieldPage(log==null?"kit":"journal");};
            var options=new WrapPanel();
            options.Children.Add(GuideLink(L("带上提纲","Brief"),()=>FieldPage("kit"),log==null&&!draft).Gap(4,0,6));
            options.Children.Add(GuideLink(draft?L("继续写","Draft"):L("写记录","Write"),()=>WriteNote(c),draft||log!=null).Gap(4,0,5));
            if(log!=null)options.Children.Add(Mini(L("往来","Log"),()=>FieldPage("journal")).Gap(4));
            return Stack(title,context.Gap(2),options.Gap(5));
        }
        FrameworkElement Activity(Map c) {
            if(fieldView=="kit")return Kit(c);
            if(fieldView=="pocket")return Pocket(c);
            if(fieldView=="journal")return Journal(c);
            if(fieldView=="write")return ComposeActivity(c);
            if(fieldView=="info")return ActivityInfo(c);
            return Summary(c);
        }
        FrameworkElement ActivityInfo(Map c){
            var group=Stack(Subhead(c.Step().S("action")));
            var plan=plans.FirstOrDefault(p=>p.S("id")==c.S("project_id"));
            if(plan!=null)group.Children.Add(Mini(plan.S("name")+"  ›",()=>Go(Page.Plan,plan.S("id"))).Gap(4));
            if(c.S("context")!="")group.Children.Add(T(c.S("context"),13,Fog).Gap(7));
            group.Children.Add(T(c.S("why"),13,Fog).Gap(6));
            group.Children.Add(T(c.Step().S("expect"),14,Snow,true).Gap(9));
            group.Children.Add(T(c.S("next_step"),13,Coral).Gap(6));
            var tools=new WrapPanel();
            tools.Children.Add(Mini(L("进展记录","Journal"),()=>FieldPage("journal")));
            tools.Children.Add(Mini(L("请 AI 帮忙","Ask AI"),()=>WriteNote(c,"question")));
            if(c.N("expires_at")-DateTimeOffset.UtcNow.ToUnixTimeSeconds()>3600){
                tools.Children.Add(Mini(L("一小时后","In an hour"),()=>Emit(new Map{
                    {"op","act"},{"id",c.S("id")},{"revision",c.Get("revision")},{"event","snooze"},{"minutes",60}})));
            }
            tools.Children.Add(Mini(L("不接这件事","Decline"),()=>{fieldView="";expanded=false;confirm="decline";Redraw();}));
            group.Children.Add(tools.Gap(9));
            group.Children.Add(Mini(L("复制给 AI 继续","Copy resume prompt"),()=>CopyMessage(plan!=null?Phrase(plan):ResumeCall(c))));
            group.MaxWidth=bodyLimit;
            return group;
        }
        FrameworkElement Kit(Map c) {
            string note=c.S("brief");
            var group=Stack(Subhead(c.Step().S("action")));
            var row=new WrapPanel();
            row.Children.Add(GuideLink(L("复制提纲","Copy brief"),()=>CopyMessage(note),true).Gap(4,0,5));
            if(c.S("pocket")!="")row.Children.Add(GuideLink(L("手机带走","Pocket note"),()=>FieldPage("pocket")).Gap(4));
            group.Children.Add(row.Gap(4));
            group.Children.Add(Selectable(note,14,Snow).Gap(12));
            group.Children.Add(T(c.Step().S("expect"),13.5,Coral,true).Gap(10));
            group.Children.Add(Mini(c.S("status")=="offered"?L("我去办，先收起","Start and tuck away"):L("收起","Tuck away"),
                ()=>{if(c.S("status")=="offered")Act(c,"start");else Go(Page.Bell);}).Gap(7));
            group.MaxWidth=bodyLimit;return group;
        }
        FrameworkElement Pocket(Map c) {
            var group=Stack(Subhead(L("带走提纲","Pocket note"),()=>FieldPage("kit")));
            string[] rows=c.Strings("pocket_code");int size=rows.Length;
            if(size>=21 && size<=185 && rows.All(line=>line.Length==size)) {
                var pixels=new byte[size*size];
                for(int i=0;i<size;i++) for(int j=0;j<size;j++)
                    pixels[i*size+j]=rows[i][j]=='1'?(byte)0:(byte)255;
                var bmp=BitmapSource.Create(size,size,96,96,PixelFormats.Gray8,null,pixels,size);
                bmp.Freeze();
                double n=Math.Min(184,bodyLimit-12);
                var img=new Image {Source=bmp,Width=n,Height=n,SnapsToDevicePixels=true,Stretch=Stretch.Fill};
                RenderOptions.SetBitmapScalingMode(img,BitmapScalingMode.NearestNeighbor);
                var card=Box(img,White,12,4,4).Gap(8);
                card.HorizontalAlignment=HorizontalAlignment.Center;
                group.Children.Add(card);
                group.Children.Add(T(L("扫码只读下方文字，无链接。","Scan for the text below. No link."),12,Fog).Gap(7));
            }
            group.Children.Add(Selectable(c.S("pocket"),13,Snow).Gap(8));
            group.Children.Add(Mini(L("复制文字","Copy text"),()=>CopyMessage(c.S("pocket"))).Gap(6));
            group.MaxWidth=bodyLimit;return group;
        }
        FrameworkElement Timeline(Map c) {
            var group=Stack();
            foreach(var note in c.Rows("updates").Reverse()){
                string type=note.S("event");
                string stamp=RecordLabel(type)+"    "+TimeText(note.N("at"));
                group.Children.Add(Short(stamp,12,Coral,true).Gap(11));
                group.Children.Add(Selectable(note.S("text"),14,Snow).Gap(2));
            }
            group.MaxWidth=bodyLimit;
            return group;
        }
        FrameworkElement Journal(Map c){
            var group=Stack(Subhead(L("这件事的进展","Field notes")));
            if(!c.Rows("updates").Any())group.Children.Add(T(L("还没有交回进展。","No updates yet."),14,Fog).Gap(9));
            var row=new WrapPanel();
            row.Children.Add(GuideLink(L("写记录","Write"),()=>WriteNote(c),true).Gap(4,0,6));
            row.Children.Add(GuideLink(L("请 AI 帮忙","Ask AI"),()=>WriteNote(c,"question")).Gap(4));
            group.Children.Add(row.Gap(4));
            group.Children.Add(Timeline(c));
            if(c.S("phase")=="needs_help") group.Children.Add(
                Mini(L("复制续接指令","Copy resume prompt"),()=>CopyMessage(ResumeCall(c))).Gap(7));
            group.MaxWidth=bodyLimit;return group;
        }
        FrameworkElement ComposeActivity(Map c) {
            var group=Stack(Subhead(c.Step().S("action")));
            var row=new WrapPanel();
            foreach(var kind in new[]{"progress","waiting","question","reply"}) {
                string op=kind;
                row.Children.Add(Tab(RecordLabel(op),dispatch==op,()=>WriteNote(c,op)).Gap(3,0,4));
            }
            group.Children.Add(row.Gap(6));
            var prompt=T(PromptFor(c),13.4,Snow,true);
            group.Children.Add(prompt.Gap(10,1));
            group.Children.Add(Compose(c,JournalKey(c),false).Gap(7));
            string foot=dispatch=="reply"?L("发送后交回结果，等 AI 接手。","Sending hands this step back to AI."):
                L("发送后任务继续。草稿仅存本机。","Sending keeps the task open. Drafts stay local.");
            group.Children.Add(T(foot,12,dispatch=="reply"?Coral:Fog).Gap(7,1));
            group.MaxWidth=bodyLimit;
            return group;
        }
    }
}
