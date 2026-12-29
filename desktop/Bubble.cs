using System;
using System.Collections.Generic;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Animation;
using System.Windows.Threading;
using Map = System.Collections.Generic.Dictionary<string,object>;
using static HumanBell.Design;

namespace HumanBell {
    internal sealed partial class Widget {
        internal const double Footprint=64;
        Action ResizeEditor;
        readonly DispatcherTimer dismiss=new DispatcherTimer();
        internal bool LeftHand => Pref.X<.5;
        internal bool High => Pref.Y<.5;
        void Tuck(double seconds) {
            dismiss.Stop();
            if(TestMode)return;
            dismiss.Interval=TimeSpan.FromSeconds(seconds);
            dismiss.Start();
        }
        internal void Flash(string message) {
            ResetField();chosen=""; Current=Page.Inbox;greeting=message;
            block=confirm="";composing=expanded=false;
            Redraw();
            Motion(64,3,4,5,5,6,0);
            Tuck(2.2);
        }
        void Motion(int ms,params int[] poses) {
            if(TestMode || icon==null || !SystemParameters.ClientAreaAnimation)return;
            var animation=new ObjectAnimationUsingKeyFrames();
            for(int i=0;i<poses.Length;i++) animation.KeyFrames.Add(
                new DiscreteObjectKeyFrame(Pose(poses[i]),KeyTime.FromTimeSpan(TimeSpan.FromMilliseconds(i*ms))));
            icon.BeginAnimation(Image.SourceProperty,animation);
        }
        internal void Reposition() => Redraw();
        void ToggleMenu() {
            if(Current==Page.Settings || Current==Page.Log || Current==Page.Plan)Go(Page.Bell);
            else Go(Page.Log);
        }
        FrameworkElement Character() {
            var iconArea=new Grid {
                Width=Footprint,Height=Footprint,Background=Brushes.Transparent,Focusable=true,
                VerticalAlignment=High?VerticalAlignment.Top:VerticalAlignment.Bottom,
                HorizontalAlignment=LeftHand?HorizontalAlignment.Left:HorizontalAlignment.Right
            };
            icon=Mascot(49);
            icon.Effect=Shadow(3,7,.32);
            iconArea.Children.Add(icon);
            var count=Pending+Unread;
            if(Current==Page.Bell && (count>0 || !Connected)) {
                var badge=Box(null,count>0?Orange:"#B1B2B2",8,0,0,White).Sized(12,12);
                badge.BorderThickness=new Thickness(1.9);
                badge.HorizontalAlignment=HorizontalAlignment.Right;
                badge.VerticalAlignment=VerticalAlignment.Top;
                badge.Gap(10,0,6);iconArea.Children.Add(badge);
            }
            var tip=Connected?
                L("点我展开或收起  ·  拖动换位置  ·  右键看记录",
                  "Click to toggle, drag to move, right-click for history")
                :L("正在连接…","Connecting…");
            iconArea.ToolTip=tip;
            ToolTipService.SetInitialShowDelay(iconArea,1150);
            SetName(iconArea,tip);
            Action toggle=()=>{
                Go(Current==Page.Bell?Page.Inbox:Page.Bell);
                if(Current==Page.Inbox)Motion(62,13,14,15,14,13,1,2,1,0);
            };
            DragArea(iconArea,toggle);
            iconArea.MouseRightButtonUp+=(s,e)=>{e.Handled=true;ToggleMenu();};
            iconArea.KeyDown+=(s,e)=>{
                if(e.Key==Key.Enter || e.Key==Key.Space){e.Handled=true;toggle();}
                else if(e.Key==Key.Apps){e.Handled=true;ToggleMenu();}
            };
            return iconArea;
        }
        internal void MakeBubble(Map c,bool entrance) {
            ResizeEditor=null;
            var face=Character();
            if(Current==Page.Bell) {
                Width=Height=Footprint;
                Children.Add(face);
                return;
            }
            bodyLimit=Math.Max(140,Math.Min(expanded?291:247,AvailableWidth-Footprint-58));
            var content=Whisper(c);
            content.HorizontalAlignment=HorizontalAlignment.Left;
            var limit=Math.Max(86,Math.Min(expanded?365:284,AvailableHeight-72));
            content.Measure(new Size(bodyLimit,double.PositiveInfinity));
            double inner=Math.Max(28, Math.Min(bodyLimit,Math.Ceiling(content.DesiredSize.Width)+1));
            double h=Math.Ceiling(content.DesiredSize.Height);
            FrameworkElement child=content;
            if(h>limit) {
                inner=bodyLimit;
                scroll=new ScrollViewer {Content=content,MaxHeight=limit, Width=inner+17,
                    HorizontalScrollBarVisibility=ScrollBarVisibility.Disabled,
                    VerticalScrollBarVisibility=ScrollBarVisibility.Auto,Focusable=false,PanningMode=PanningMode.VerticalOnly};
                child=scroll;inner+=17;h=limit;
            }
            var shell=Box(child,Coal,20,14,10);
            shell.Width=inner+28;
            shell.VerticalAlignment=VerticalAlignment.Center;
            shell.HorizontalAlignment=HorizontalAlignment.Center;
            var ink=new Grid {Width=shell.Width, Height=Math.Max(45,h+21),VerticalAlignment=VerticalAlignment.Center};
            // A tapered tail is drawn from the bubble toward the bell's eyes.
            var tail=new System.Windows.Shapes.Path {
                Data=Geometry.Parse("M 0 0 Q 2 10 14 14 Q 4 16 -4 11 Z"),
                Fill=B(Coal),Width=18,Height=16,Stretch=Stretch.Fill,
                HorizontalAlignment=LeftHand?HorizontalAlignment.Left:HorizontalAlignment.Right,
                VerticalAlignment=High?VerticalAlignment.Top:VerticalAlignment.Bottom,
                Margin=new Thickness(LeftHand?-8:0,High?12:0,LeftHand?0:-8,High?0:12),
                RenderTransformOrigin=new Point(.5,.5),
                RenderTransform=new ScaleTransform(LeftHand?-1:1,High?-1:1),
                IsHitTestVisible=false
            };
            ink.Children.Add(tail);ink.Children.Add(shell);
            ink.Effect=Shadow(4,13,.26);
            Width=ink.Width+Footprint+14;
            Height=Math.Max(Footprint,ink.Height+24);
            ink.HorizontalAlignment=LeftHand?HorizontalAlignment.Right:HorizontalAlignment.Left;
            ink.Margin=new Thickness(LeftHand?0:12,0,LeftHand?12:0,0);
            if(editor!=null && child==content) {
                ResizeEditor=()=>{
                    content.Measure(new Size(bodyLimit,double.PositiveInfinity));
                    ink.Height=Math.Max(45,Math.Min(limit,Math.Ceiling(content.DesiredSize.Height))+21);
                    Height=Math.Max(Footprint,ink.Height+24);
                    OnLayout();
                };
            }
            Children.Add(ink);
            Children.Add(face);
            if(entrance && !TestMode && SystemParameters.ClientAreaAnimation) {
                ink.RenderTransformOrigin=new Point(LeftHand?0:1, High ? .21 : .8);
                var grow=new ScaleTransform(1,1);
                ink.RenderTransform=grow;
                var pop=new DoubleAnimation(.80,1,TimeSpan.FromMilliseconds(236)){
                    EasingFunction=new BackEase {Amplitude=.53,EasingMode=EasingMode.EaseOut}
                };
                grow.BeginAnimation(ScaleTransform.ScaleXProperty,pop);
                grow.BeginAnimation(ScaleTransform.ScaleYProperty,pop);
                ink.BeginAnimation(OpacityProperty,new DoubleAnimation(.15,1,TimeSpan.FromMilliseconds(120)));
            }
            toast=Box(null,Ink,12,11,9).Gap(0,7,7,6);
            toast.VerticalAlignment=VerticalAlignment.Bottom;toast.HorizontalAlignment=HorizontalAlignment.Center;
            toast.Visibility=Visibility.Collapsed;toast.IsHitTestVisible=false;
            Children.Add(toast);
        }
    }
}
