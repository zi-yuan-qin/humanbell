using System;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using Map = System.Collections.Generic.Dictionary<string,object>;
using static HumanBell.Design;

namespace HumanBell {
    internal sealed partial class Widget {
        FrameworkElement History() {
            var body=Stack();
            if(plans.Length>0) {
                body.Children.Add(T(L("项目","Projects"),14,Quiet,true).Gap(0,0,0,10));
                foreach(var p in plans) {
                    string projectName=p.S("name");
                    string progress=Title(p.S("status"))+"    "+Done(p)+" / "+Total(p);
                    var content=Stack(Pair(Short(projectName,15,Light,true),Short(progress,12,Green,true).Gap(0,8)),
                        Progress(Done(p),Total(p)).Gap(9));
                    body.Children.Add(Clickable(content,projectName,()=>Go(Page.Plan,p.S("id")),Card,Mint,12,Line,12,12).Gap(0,0,0,8));
                }
            }
            if(calls.Length>0) {
                body.Children.Add(T(L("请求与结果","Calls & results"),14,Quiet,true).Gap(6,0,0,9));
                foreach(var c in calls) {
                    string id=c.S("id");
                    bool received=c.S("receipt")!="";
                    var status=unread.Contains(id)?L("新结果","New result"):
                        received?L("已交回结果","Returned"):c.Field()&&c.Waiting()?StageName(c):Title(c.S("status"));
                    var top=Pair(Short(c.S("project_name")!=""?c.S("project_name"):TimeText(c.N("updated_at")),12,Quiet),
                        Short(status,12,c.Waiting()?Rust:received?Green:Quiet,true).Gap(0,9));
                    var card=Stack(top,T(c.Step().S("action"),14,Light,true).Gap(4));
                    var entry=Clickable(card,c.Step().S("action"),()=>Go(Page.Inbox,id),
                        c.Waiting()?Peach:Card,Pale,12,Line,12,9);
                    body.Children.Add(entry.Gap(0,0,0,8));
                }
            }
            if(plans.Length==0 && calls.Length==0)
                body.Children.Add(Stack(Mascot(83).Gap(8,0,0,14),T(L("还没有接力记录","No handoffs yet"),19,Light,true),
                    T(L("在对话里用 $humanbell 交给 AI 一项任务。","Give your AI a task with $humanbell."),14,Quiet).Gap(6)));
            return body;
        }
        FrameworkElement Plan() {
            var plan=plans.FirstOrDefault(p=>p.S("id")==selectedPlan);
            if(plan==null)return T(L("没有这条项目记录。","Project not found."));
            bool active=plan.S("status")=="active";
            var body=Stack(Pair(T(plan.S("name"),20,Light,true),Chip(Title(plan.S("status")),Mint,Green).Gap(0,8)),
                T(plan.S("goal"),14,Quiet).Gap(5),
                Pair(Progress(Done(plan),Total(plan)), Short(Done(plan)+" / "+Total(plan),12,Quiet,true).Gap(0,10)).Gap(11));
            if(active)body.Children.Add(ButtonText(L("复制项目续接指令","Copy project resume prompt"),()=>CopyMessage(Phrase(plan)),"soft",13).Gap(9));
            foreach(var step in plan.Rows("steps")) {
                string id=step.S("call_id");
                string state=step.S("state");
                bool human=step.S("owner")=="human";
                bool complete=state=="done";
                string flag=step.S("phase")!="" && (state=="offered" || state=="started") ?StageName(step):Title(state);
                string color=complete?Green:state is "ready" or "offered" or "started"?Rust:Quiet;
                var who=Chip(human?L("我","Me"):"AI",human?Peach:Mint,human?Rust:Green);
                var text=Pair(T(step.S("title"),14,Light,true).Gap(0,9,6),who,true);
                var head=Pair(text,Short(flag,12,color,true));
                var row=Stack(head);
                if(step.S("output")!="") {
                    row.Children.Add(Selectable(step.S("output"),13,"#DDDCD6").Gap(7,1));
                }
                var saved=calls.FirstOrDefault(c=>c.S("id")==id);
                if(saved!=null) {
                    string label=saved.Waiting()?L("现在回复","Reply now"):L("查看接力","View handoff");
                    row.Children.Add(ButtonText(label,()=>Go(Page.Inbox,id),saved.Waiting()?"small":"link",13).Gap(5));
                }
                body.Children.Add(Box(row,Card,13,12,11,Line).Gap(9));
            }
            string action=active?"cancel_project":"forget_project";
            string confirmText=active?L("停止这个项目，撤回待办请求","Stop project & withdraw open calls")
                :L("永久删除项目和关联的回复","Erase project and linked replies");
            if(confirm==action)body.Children.Add(Ask(confirmText,active?L("确认停止","Stop"):L("确认删除","Erase"),
                ()=>Emit(new Map {{"op",action},{"id",plan.S("id")}})).Gap(15));
            else body.Children.Add(ButtonText(active?L("停止项目","Stop project"):L("删除项目","Erase project"),
                ()=>{confirm=action;Redraw();},"ghost",13).Gap(10));
            return body;
        }
        FrameworkElement Setting(string label,bool value,Action change) {
            var state=new Grid {Width=34,Height=20};
            state.Children.Add(Box(null,value?Green:"#626365",10));
            var knob=Dot(value?Ink:Light,14);
            knob.HorizontalAlignment=value?HorizontalAlignment.Right:HorizontalAlignment.Left;
            state.Children.Add(knob.Gap(0,3,3));
            return Clickable(Pair(T(label,14,Light),state.Gap(0,12)),label+L(value?"，开":"，关",value?", on":", off"),change,
                "#00000000",Card,9,null,4,6).Gap(0,0,0,2);
        }
        FrameworkElement Settings() {
            return Stack(
                Setting(L("来消息时展开","Expand on arrival"),Pref.AutoOpen,()=>{Pref.AutoOpen=!Pref.AutoOpen;Save();}),
                Setting(L("提示音","Chime"),Pref.Sound,ChangeSound),
                Setting(L("始终置顶","Always on top"),Pref.Pinned,ChangePin),
                ButtonText(L("English","中文"),()=>{Pref.English=!Pref.English;Save();},"outline",13).Gap(6),
                T(L("记录保存在本机，未加密。请勿填写密码或验证码。","Local history is unencrypted. Never send passwords or verification codes."),12,Quiet).Gap(12,4,4),
                Rule().Gap(12,0,0,8),
                ButtonText(L("复制给 AI 的指令","Copy prompt for AI"),()=>CopyMessage(Phrase()),"soft",13),
                Pair(ButtonText(L("隐藏到托盘","Hide to tray"),OnHide,"ghost",13),ButtonText(L("退出","Quit"),OnExit,"ghost",13).Gap(0,8,8)).Gap(5)
            );
        }
    }
}
