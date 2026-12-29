using System;
using System.Collections.Generic;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using Map = System.Collections.Generic.Dictionary<string,object>;
using static HumanBell.Design;

namespace HumanBell {
    internal sealed partial class Widget {
        string Phrase(Map p=null) {
            string id=p.S("id");
            if(id!="")return L("用 $humanbell 续接项目 "+id+"。先读取项目状态和我已回复的内容，完成已就绪的步骤，别重复问。",
                "Use $humanbell to resume project "+id+". Read my replies, continue ready steps and do not repeat existing calls.");
            return L("用 $humanbell 推进这个项目。先做你能做的，真正需要我出面沟通、实地走访或亲手做的工作，用 humancall 交给桌面铃铛。备好提纲，说明要带回什么。中途我可以报进展、问你怎么办。拿到真实结果后你继续做。\n\n项目目标是",
                "Use $humanbell for this project. Prepare the work, then use humancall for conversations, fieldwork or tasks requiring my involvement. Provide a brief, help along the way, and continue using the real outcome.\n\nMy goal is ");
        }
        string ResumeCall(Map c)=>c.Field()?L("用 $humanbell 续接 "+c.S("id")+"。先读进展，有求助用 assist 回答，拿到实际结果再推进。不要重复发起。","Use $humanbell to resume "+c.S("id")+". Check updates, assist with open questions and continue only on actual outcomes."):L("用 $humanbell 继续处理请求 "+c.S("id")+"，读取我的真实回复并完成先前承诺的工作。不要重复发起。",
            "Use $humanbell to read my reply to "+c.S("id")+" and complete the promised work without a duplicate call.");
        static int Done(Map p)=>p.Rows("steps").Count(x=>x.S("state") is "done" or "adapted");
        static int Total(Map p)=>p.Rows("steps").Count();
        string Title(string s) {
            switch(s) {
                case "offered":return L("轮到你","Your turn");
                case "started":return L("已开始","Started");
                case "snoozed":return L("已暂缓","Snoozed");
                case "blocked":return L("遇到困难","Blocked");
                case "declined":return L("已婉拒","Declined");
                case "expired":return L("已过期","Expired");
                case "cancelled":return L("已撤回","Cancelled");
                case "replied":return L("已回复","Replied");
                case "answered":return L("等 AI 接手","With AI");
                case "done":return L("已完成","Done");
                case "ready":return L("可以开始","Ready");
                case "adapted":return L("已绕行","Adapted");
                case "missing":return L("回复已移除","Removed");
                case "active":return L("进行中","Active");
                case "completed":return L("已完成","Done");
                case "completed_with_gaps":return L("有保留项","With gaps");
                default:return L("等待前置步骤","Waiting");
            }
        }
        string TimeText(double unix) {
            var d=DateTimeOffset.FromUnixTimeSeconds((long)Math.Max(0,unix)).LocalDateTime;
            return d.ToString(d.Date==DateTime.Today?"HH:mm":Pref.English?"MMM d  HH:mm":"M 月 d 日  HH:mm");
        }
        const string Coal="#232425", Smoke="#383A3B", Snow="#FFFCF4", Tangerine="#FF824C", Fog="#CBCBC3";
        bool composing, expanded;
        readonly HashSet<string> pathDrafts=new HashSet<string>();
        string greeting="";
        Button Mark(string code, string help,Action run,double n=26) {
            var path=code switch {
                "pen"=>"M4,17 L5,13 L16,2 L20,6 L9,17 L4,18 Z M14,4 L18,8",
                "send"=>"M4,11 H20 M13,4 L20,11 L13,18",
                "back"=>"M20,11 H4 M11,4 L4,11 L11,18",
                "copy"=>"M8,7 H19 V20 H8 Z M4,16 H2 V2 H14 V4",
                "tick"=>"M3,11 L8,16 L20,4",
                _=>"M5,5 L17,17 M17,5 L5,17"
            };
            FrameworkElement element;
            if(code=="more")element=Row(Dot(Fog,3),Dot(Fog,3).Gap(0,3,3),Dot(Fog,3));
            else element=new System.Windows.Shapes.Path {Data=Geometry.Parse(path),
                Stroke=B(code=="send"?Ink:code=="tick"?Tangerine:Snow),StrokeThickness=1.75,
                StrokeStartLineCap=PenLineCap.Round,StrokeEndLineCap=PenLineCap.Round,
                StrokeLineJoin=PenLineJoin.Round,Width=13,Height=13,Stretch=Stretch.Uniform};
            element.HorizontalAlignment=HorizontalAlignment.Center;
            element.VerticalAlignment=VerticalAlignment.Center;
            var b=Clickable(element,help,run,code=="send"?Tangerine:"#00000000",code=="send"?"#FFAB76":"#4E5051",n/2);
            b.Width=n;b.Height=n;b.ToolTip=help;
            return b;
        }
        Button Reply(string text,Action run,bool soft=false) {
            var label=T(text,13.2,soft?Snow:Ink,true);
            label.MaxWidth=Math.Max(80,bodyLimit-27);
            label.TextAlignment=TextAlignment.Center;
            var b=Clickable(label,text,run,soft?Smoke:Snow,soft?"#555957":"#FFB990",16,null,11,4);
            b.MinHeight=32;
            b.ToolTip=L("点一下直接回复","Click to reply");
            return b;
        }

        double bodyLimit;
        FrameworkElement Mini(string text,Action action) {
            var b=Clickable(T(text,13,Snow),text,action,"#00000000",Smoke,8,null,6,5);
            b.MinHeight=30;return b;
        }
        FrameworkElement LineTop(string text,Action context,string iconName="more",string hint="") {
            var line=T(text,16,Snow,true);
            line.MaxWidth=Math.Max(90,bodyLimit-30);
            if(!expanded) {
                line.MaxHeight=49;
                line.TextTrimming=TextTrimming.CharacterEllipsis;
                if(text.Length>22)line.ToolTip=text;
            }
            var more=Mark(iconName,hint!=""?hint:L("查看上下文和更多操作","Details and more"),context);
            line.Cursor=Cursors.Hand;
            line.MouseLeftButtonUp+=(s,e)=>{e.Handled=true;context();};
            return Row(line,more.Gap(0,6,-4));
        }
        void ReturnToQuestion() {
            ResetField();expanded=false;block="";composing=false;confirm="";Redraw();
        }
        FrameworkElement Whisper(Map c) {
            if(problem!="")return T(problem,14,Snow,true);
            if(greeting!="")return T(greeting,15,Snow,true).Gap(1,2,2,1);
            if(c==null) {
                if(!Connected)return T(L("稍等一下…","One moment…"),14,Fog);
                return Row(Mini(L("复制给 AI 的指令","Copy prompt for AI"),()=>{
                    try {Clipboard.SetText(Phrase());Flash(L("已复制。","Copied."));}
                    catch {Notice(L("剪贴板忙，请重试。","Clipboard busy."));}
                }),Mark("more",L("接力记录","History"),()=>Go(Page.Log)));
            }
            string id=c.S("id");
            var step=c.Step();
            if(c.Field() && c.Waiting() && confirm!="decline")return Activity(c);
            if(expanded)return Details(c);
            if(c.S("receipt")!="") {
                string text=c.S("receipt");
                return LineTop(text,()=>{expanded=true;Redraw();});
            }
            if(!c.Waiting()) {
                if(c.S("status")=="snoozed")
                    return Row(T(TimeText(c.N("snoozed_until"))+L(" 再提醒"," · snoozed"),14,Snow),
                        Mini(L("现在继续","Resume"),()=>Act(c,"wake")).Gap(0,6));
                string state=c.S("status") switch {
                    "replied"=> c.N("read_by_agent_at")>0?L("AI 已读","Collected"):L("等 AI 读取","Waiting for AI"),
                    "blocked"=>L("已说明困难","Blocker sent"),
                    _=>Title(c.S("status"))
                };
                if(c.Field() && c.S("status")=="replied")
                    return Row(Short(state,13,Fog,true),Mini(L("复制续接指令","Copy resume prompt"),()=>CopyMessage(ResumeCall(c))).Gap(0,5),
                        Mark("more",L("详情","Details"),()=>{expanded=true;Redraw();}));
                return Row(Mark("tick",L("收起","Collapse"),()=>Go(Page.Bell),22),
                    Short(state,14,Snow,true).Gap(0,3,5),Mark("more",L("详情","Details"),()=>{expanded=true;Redraw();}));
            }
            if(confirm=="decline")return Stack(T(L("先不做这一步？","Pass on this step?"),15,Snow,true),
                Row(Reply(L("先不做","Pass"),()=>Act(c,"decline")),Mini(L("返回","Back"),ReturnToQuestion).Gap(0,5)).Gap(7));
            bool stuck=block==id;
            var options=step.Strings("options");
            var actions=Stack(LineTop(stuck?L("哪里卡住了？","What’s in the way?"):step.S("action"),
                ()=>{if(stuck || composing)ReturnToQuestion();else {expanded=true;Redraw();}},
                stuck||composing?"back":"more",stuck||composing?L("返回","Back"):""));
            var key=id+"/"+c.S("mode")+(stuck?"/block":"/reply");
            if(stuck || composing || options.Length==0) {
                actions.Children.Add(Compose(c,key,stuck).Gap(7));return actions;
            }
            var choices=new WrapPanel {MaxWidth=bodyLimit+4};
            var full=c.Obj("step").Strings("options");
            bool abbreviated=c.S("mode")=="tiny" && full.Length==options.Length && full.Length>1 &&
                options.Select((item,i)=>item.ToUpperInvariant()==((char)('A'+i)).ToString()).All(b=>b);
            for(int i=0;i<options.Length;i++) {
                var val=options[i];
                var caption=abbreviated?val+"  "+full[i]:val;
                var button=Reply(caption,()=>Act(c,"reply",val));
                button.Gap(4,0,5);choices.Children.Add(button);
            }
            choices.Children.Add(Mark("pen",L("自己写一句","Write a reply"),()=>Write(c),30).Gap(4));
            actions.Children.Add(choices.Gap(2));
            return actions;
        }
        void Write(Map c,bool obstacle=false) {
            block=obstacle?c.S("id"):"";
            composing=true;expanded=false;confirm="";Redraw();
            editor?.Focus();
            if(editor!=null)editor.CaretIndex=editor.Text.Length;
        }
        // A drop only prepares an editable reply. It never opens or submits the files.
        void OfferPaths(DragEventArgs e) {
            var target=Primary();
            bool ok=!busy && Connected && (Current==Page.Inbox || Current==Page.Bell)
                && target.Waiting() && greeting=="" && confirm=="" && e.Data.GetDataPresent(DataFormats.FileDrop);
            e.Effects=ok?DragDropEffects.Copy:DragDropEffects.None;
            e.Handled=true;
            if(!ok || e.RoutedEvent!=PreviewDropEvent || !(e.Data.GetData(DataFormats.FileDrop) is string[] paths))return;
            Stage(target,paths);
        }
        internal void Stage(Map target,string[] paths) {
            if(Current==Page.Bell)Go(Page.Inbox,target.S("id"));
            if(editor==null){if(target.Field())WriteNote(target);else Write(target);}
            if(editor==null)return;
            string next=(editor.Text.TrimEnd()+"\n"+string.Join("\n",paths)).Trim();
            if(next.Length>editor.MaxLength){Notice(L("路径太长","Paths too long"));return;}
            pathDrafts.Add(shownKey);
            editor.Text=next;
            Redraw();
            editor.Focus();editor.CaretIndex=next.Length;
        }
        FrameworkElement Compose(Map c,string key,bool stuck) {
            shownKey=key;
            string hint=stuck?L("告诉我哪里不方便…","What happened?"):c.Step().S("expect");
            if(c.Field())hint=L("写现场情况，或拖入文件…","Notes or a file path…");
            if(string.IsNullOrEmpty(hint))hint=L("回复一句…","Reply…");
            var field=editor=new TextBox {
                Text=drafts.TryGetValue(key,out var draft)?draft:"",
                Background=Brushes.Transparent, BorderThickness=new Thickness(0),Padding=new Thickness(0),
                Foreground=B(Snow),CaretBrush=B(Tangerine),SelectionBrush=B("#E26228"),
                MinHeight=c.Field()?59:21,MaxHeight=c.Field()?130:91,MaxLength=c.Field()?8000:2000,FontSize=14,FontFamily=UI,IsReadOnly=busy,
                AcceptsReturn=true,TextWrapping=TextWrapping.Wrap,
                VerticalContentAlignment=c.Field()?VerticalAlignment.Top:VerticalAlignment.Center,VerticalScrollBarVisibility=ScrollBarVisibility.Auto,
                AllowDrop=true, ToolTip=L("可拖入文件路径。Ctrl + Enter 发送。","Drop paths here. Ctrl + Enter to send.")
            };
            SetName(field,hint);
            var placeholder=Short(hint,13,Fog);placeholder.IsHitTestVisible=false;
            if(c.Field())placeholder.VerticalAlignment=VerticalAlignment.Top;
            var layer=new Grid {VerticalAlignment=VerticalAlignment.Center,Margin=new Thickness(5,0,5,0)};
            layer.Children.Add(field);layer.Children.Add(placeholder);
            Action send=()=>{
                if(busy || string.IsNullOrWhiteSpace(field.Text))return;
                if(c.Field() && dispatch!="reply" && field.Text.Length>3000){
                    Notice(L("进展最多 3000 字，可分开记录。","Updates can hold 3,000 characters."));return;
                }
                Act(c,c.Field()?dispatch:(stuck?"block":"reply"),field.Text);
            };
            var push=submit=Mark("send",c.Field()?RecordLabel(dispatch)+L(" · 发送给 AI"," · Send to AI"):L("发给 AI","Send to AI"),send,28);
            var border=Box(Pair(layer,push),Smoke,16,5,4);
            var privacy=T(L("只发送路径，请确认 AI 可以读取文件。","Path only. Share files the agent may read."),12,Fog).Gap(5,4);
            border.Width=Math.Max(124,bodyLimit-1);
            Action changed=()=>{
                if(field.Text.Length==0){drafts.Remove(key);pathDrafts.Remove(key);}else drafts[key]=field.Text;
                privacy.Visibility=pathDrafts.Contains(key)?Visibility.Visible:Visibility.Collapsed;
                push.IsEnabled=!busy&&!string.IsNullOrWhiteSpace(field.Text);
                placeholder.Visibility=field.Text.Length>0?Visibility.Collapsed:Visibility.Visible;
            };
            field.TextChanged+=(s,e)=>{
                changed();
                if(c.Field())RememberMode(key);
                if(ResizeEditor!=null)Dispatcher.BeginInvoke(new Action(()=>{if(field==editor)ResizeEditor?.Invoke();}));
            };
            field.PreviewKeyDown+=(s,e)=>{
                if(e.Key==Key.Enter && Keyboard.Modifiers==ModifierKeys.Control){e.Handled=true;send();}
            };
            changed();
            return Stack(border,privacy);
        }
        FrameworkElement Details(Map c) {
            var group=Stack();
            string id=c.S("id");
            var plan=plans.FirstOrDefault(p=>p.S("id")==c.S("project_id"));
            if(plan!=null)group.Children.Add(Mini(plan.S("name")+"  "+Done(plan)+"/"+Total(plan)+"  ›",()=>Go(Page.Plan,plan.S("id"))));
            group.Children.Add(LineTop(c.Step().S("action"),ReturnToQuestion,"back",L("返回","Back")));
            if(c.Waiting()) {
                if(c.S("context")!="")group.Children.Add(T(c.S("context"),13,Fog).Gap(5));
                group.Children.Add(T(c.S("why"),13,Fog).Gap(4));
                group.Children.Add(T(c.Step().S("expect"),13,Snow,true).Gap(7));
                group.Children.Add(T(c.S("next_step"),13,Tangerine).Gap(4));
                var row=new WrapPanel();
                if(c.S("mode")=="full"&&c.Obj("tiny")!=null) {
                    var small=Reply(L("缩成 ","Try ")+c.Obj("tiny").N("seconds")+L(" 秒"," s"),()=>Act(c,"shrink"),true);
                    small.ToolTip=c.Obj("tiny").S("action");row.Children.Add(small.Gap(4,0,5));
                }
                if(c.N("expires_at")-DateTimeOffset.UtcNow.ToUnixTimeSeconds()>600)
                    row.Children.Add(Mini(L("10 分钟后","Snooze"),()=>Act(c,"snooze")).Gap(4));
                row.Children.Add(Mini(L("卡住了","Stuck"),()=>Write(c,true)).Gap(4));
                row.Children.Add(Mini(L("先不做","Pass"),()=>{expanded=false;confirm="decline";Redraw();}).Gap(4));
                row.Children.Add(Mini(L("自己写","Write"),()=>Write(c)).Gap(4));
                group.Children.Add(row.Gap(5));
            } else {
                foreach(string k in new[]{"reply","receipt"}) if(c.S(k)!="") {
                    var txt=Selectable(c.S(k),14,k=="receipt"?Snow:Fog);
                    group.Children.Add(txt.Gap(6));
                }
                if(c.Field())group.Children.Add(Timeline(c));
                if(c.S("receipt")!="")group.Children.Add(Mini(L("复制结果","Copy result"),()=>CopyMessage(c.S("receipt"))));
                else if(c.S("status")=="replied" || c.S("status")=="blocked") {
                    group.Children.Add(T(c.N("read_by_agent_at")>0?L("调用端已读取。","Collected."):L("等 AI 读取。","Waiting for pickup."),13,Fog).Gap(5));
                    group.Children.Add(Mini(L("复制续接指令","Copy resume prompt"),()=>CopyMessage(plan!=null?Phrase(plan):ResumeCall(c))));
                }
                if(confirm=="forget")group.Children.Add(Reply(L("确认删除本条记录","Confirm deletion"),()=>Act(c,"forget"),true));
                else group.Children.Add(Mini(L("删除记录","Erase"),()=>{confirm="forget";Redraw();}));
            }
            group.MaxWidth=bodyLimit;
            return group;
        }
        FrameworkElement Ask(string label,string yes,Action action) {
            var pair=Pair(ButtonText(yes,action,"red",13),ButtonText(L("取消","Back"),()=>{confirm="";Redraw();},"soft",13).Gap(0,9));
            return Stack(T(label,13,Red,true),pair.Gap(6));
        }
    }
}
