using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Effects;
using System.Windows.Media.Imaging;
using System.Windows.Shapes;

namespace HumanBell {
    // All labels are plain text. In particular, a message cannot create links,
    // rich text, shell commands, or XAML.
    internal static class Design {
        public const string Paper="#232425", Ink="#1E201C", Quiet="#C3C4BE", Pale="#434547";
        public const string Orange="#FF6029", Rust="#FFAB7F", Green="#9FE0C3", Mint="#2D4740";
        public const string White="#FFFFFF", Line="#464748", Peach="#50362A", Red="#FFAE98";
        public const string Card="#303233", Light="#FFFCF4";
        static readonly Dictionary<string,SolidColorBrush> colors = new Dictionary<string,SolidColorBrush>();
        static readonly Dictionary<string,BitmapSource> images = new Dictionary<string,BitmapSource>();
        internal static readonly FontFamily UI = new FontFamily("Microsoft YaHei UI, Microsoft YaHei, Noto Sans SC, Segoe UI, Arial");
        internal static readonly FontFamily BoldUI = new FontFamily("Segoe UI Variable Display, Microsoft YaHei UI, Noto Sans SC, Segoe UI");

        internal static SolidColorBrush B(string s) {
            if (colors.TryGetValue(s, out var b)) return b;
            var c = new SolidColorBrush((Color)ColorConverter.ConvertFromString(s));
            c.Freeze();
            return colors[s]=c;
        }
        static BitmapSource strip;
        internal static BitmapSource Pose(int number=0) {
            if(images.TryGetValue(number.ToString(),out var image))return image;
            if(strip==null) {
                using(var data=Assembly.GetExecutingAssembly().GetManifestResourceStream("poses.png")) {
                    var sheet=new BitmapImage();
                    sheet.BeginInit();sheet.StreamSource=data;sheet.CacheOption=BitmapCacheOption.OnLoad;
                    sheet.EndInit();sheet.Freeze();strip=sheet;
                }
            }
            int s=strip.PixelWidth/4;
            var frame=new CroppedBitmap(strip,new Int32Rect(s*(number%4),s*(number/4),s,s));
            frame.Freeze();
            return images[number.ToString()]=frame;
        }
        internal static Image Mascot(double side) {
            var im=new Image {Source=Pose(), Width=side, Height=side,Stretch=Stretch.Uniform,SnapsToDevicePixels=true};
            RenderOptions.SetBitmapScalingMode(im,BitmapScalingMode.HighQuality);
            return im;
        }
        internal static TextBlock T(string content, double size=14, string color=Ink, bool bold=false) {
            var label = new TextBlock {
                Text=content ?? "", Foreground=B(color), FontSize=size,
                FontFamily=bold?BoldUI:UI, FontWeight=bold?FontWeights.Bold:FontWeights.Normal,
                LineStackingStrategy=LineStackingStrategy.BlockLineHeight,
                LineHeight=Math.Ceiling(size*1.46), TextWrapping=TextWrapping.Wrap,
                VerticalAlignment=VerticalAlignment.Center
            };
            TextOptions.SetTextFormattingMode(label,TextFormattingMode.Display);
            return label;
        }
        internal static TextBlock Short(string content, double size=13, string color=Quiet, bool bold=false) {
            var label=T(content,size,color,bold);
            label.TextWrapping=TextWrapping.NoWrap;
            label.TextTrimming=TextTrimming.CharacterEllipsis;
            return label;
        }
        internal static TextBox Selectable(string value, double size=14, string color=Ink) {
            var box = new TextBox {
                Text=value ?? "", Background=Brushes.Transparent, BorderThickness=new Thickness(0),
                IsReadOnly=true, IsReadOnlyCaretVisible=false, AcceptsReturn=true,
                FontSize=size, FontFamily=UI, Foreground=B(color), TextWrapping=TextWrapping.Wrap,
                Padding=new Thickness(0), HorizontalScrollBarVisibility=ScrollBarVisibility.Disabled,
                SelectionBrush=B("#FFC7A9"), CaretBrush=B(Ink)
            };
            return box;
        }
        internal static Border Box(UIElement child,string bg,double radius,double x=0,double y=0,string edge=null) =>
            new Border {Child=child,Background=B(bg),CornerRadius=new CornerRadius(radius),Padding=new Thickness(x,y,x,y),
                BorderBrush=edge!=null?B(edge):Brushes.Transparent,BorderThickness=new Thickness(edge!=null?1:0)};
        internal static DropShadowEffect Shadow(double depth=5,double blur=16,double opacity=.23) =>
            new DropShadowEffect {BlurRadius=blur, Opacity=opacity,ShadowDepth=depth,Direction=270,Color=Color.FromRgb(40,34,20)};
        internal static StackPanel Stack(params UIElement[] children) {
            var s=new StackPanel();
            foreach(var child in children) if(child!=null)s.Children.Add(child);
            return s;
        }
        internal static StackPanel Row(params UIElement[] children) {
            var r=Stack(children);
            r.Orientation=Orientation.Horizontal;
            r.VerticalAlignment=VerticalAlignment.Center;
            return r;
        }
        internal static TEl Gap<TEl>(this TEl child,double top=0,double left=0,double right=0,double bottom=0) where TEl:FrameworkElement {
            child.Margin=new Thickness(left,top,right,bottom); return child;
        }
        internal static Border Rule()=>new Border {Background=B(Line), Height=1};
        internal static Border Dot(string c, double diameter=7) => Box(null,c,diameter/2).Sized(diameter,diameter);
        internal static Border Sized(this Border b,double w,double h) {b.Width=w;b.Height=h;return b;}
        internal static Grid Pair(FrameworkElement flex,FrameworkElement side,bool onLeft=false) {
            var grid=new Grid();
            grid.ColumnDefinitions.Add(new ColumnDefinition {Width=onLeft?GridLength.Auto:new GridLength(1,GridUnitType.Star)});
            grid.ColumnDefinitions.Add(new ColumnDefinition {Width=onLeft?new GridLength(1,GridUnitType.Star):GridLength.Auto});
            Grid.SetColumn(flex,onLeft?1:0);Grid.SetColumn(side,onLeft?0:1);
            grid.Children.Add(flex); grid.Children.Add(side);
            return grid;
        }
        internal static Border Chip(string label, string fill=Pale, string ink=Quiet) {
            var b=Box(Short(label,12,ink,true),fill,9,9,4);
            b.HorizontalAlignment=HorizontalAlignment.Left;
            return b;
        }
        internal static Border Progress(int done, int total) {
            var row=new Grid {Height=5};
            for(int i=0;i<total;i++) {
                row.ColumnDefinitions.Add(new ColumnDefinition());
                var d=Box(null,i<done?Green:"#565858",2.5).Gap(0,0,i==total-1?0:3);
                Grid.SetColumn(d,i);row.Children.Add(d);
            }
            return Box(row,"#00000000",0);
        }
        internal static void SetName(DependencyObject item,string label) {
            if(!string.IsNullOrEmpty(label)) AutomationProperties.SetName(item,label);
        }
        // A simple template avoids Windows button chrome, while retaining native
        // keyboard focus and UI semantics. No XAML is loaded from runtime data.
        private static ControlTemplate Template(double r) {
            var shell=new FrameworkElementFactory(typeof(Border));
            shell.SetValue(Border.CornerRadiusProperty,new CornerRadius(r));
            shell.SetValue(Border.BackgroundProperty,new TemplateBindingExtension(Control.BackgroundProperty));
            shell.SetValue(Border.BorderBrushProperty,new TemplateBindingExtension(Control.BorderBrushProperty));
            shell.SetValue(Border.BorderThicknessProperty,new TemplateBindingExtension(Control.BorderThicknessProperty));
            shell.SetValue(Border.PaddingProperty,new TemplateBindingExtension(Control.PaddingProperty));
            var body=new FrameworkElementFactory(typeof(ContentPresenter));
            body.SetValue(ContentPresenter.HorizontalAlignmentProperty,new TemplateBindingExtension(Control.HorizontalContentAlignmentProperty));
            body.SetValue(ContentPresenter.VerticalAlignmentProperty,VerticalAlignment.Center);
            body.SetValue(ContentPresenter.ContentProperty,new TemplateBindingExtension(ContentControl.ContentProperty));
            shell.AppendChild(body);
            return new ControlTemplate(typeof(Button)){VisualTree=shell};
        }
        static readonly Dictionary<double,ControlTemplate> templates = new Dictionary<double,ControlTemplate>();
        internal static Button Clickable(FrameworkElement body,string title,Action action,string fill="#00000000",string hover=Pale,
                double radius=10,string edge=null,double px=0,double py=0) {
            if(!templates.TryGetValue(radius,out var template)) templates[radius]=template=Template(radius);
            var b=new Button {Content=body,Template=template,Background=B(fill),BorderBrush=B(edge??"#00000000"),
                BorderThickness=new Thickness(1), Padding=new Thickness(px,py,px,py),FontFamily=UI,
                Cursor=Cursors.Hand,HorizontalContentAlignment=HorizontalAlignment.Stretch,
                VerticalContentAlignment=VerticalAlignment.Center,SnapsToDevicePixels=true};
            SetName(b,title);
            b.Click+=(s,e)=>{e.Handled=true;action();};
            b.MouseEnter+=(s,e)=>b.Background=B(hover);
            b.MouseLeave+=(s,e)=>b.Background=B(fill);
            b.GotKeyboardFocus+=(s,e)=>b.BorderBrush=B("#ED8849");
            b.LostKeyboardFocus+=(s,e)=>b.BorderBrush=B(edge??"#00000000");
            b.IsEnabledChanged+=(s,e)=>b.Opacity=b.IsEnabled?1:.48;
            return b;
        }
        internal static Button ButtonText(string label,Action action,string kind="ghost",double sz=14) {
            string fill="#00000000", hover="#414344", ink=Quiet,edge=null;
            double h=34, padding=5;
            switch(kind) {
                case "primary": fill=Orange;hover="#FF763E";ink=Ink;h=44;padding=13;break;
                case "dark": fill=Ink;hover="#35372E";ink=White;h=43;padding=12;break;
                case "soft": fill=Pale;ink=Light;h=34;padding=11;break;
                case "outline": fill=Card;edge=Line;ink=Light;hover=Pale;h=34;padding=12;break;
                case "small": fill=Peach;ink=Rust;hover="#624232";h=33;padding=9;break;
                case "red": fill="#492F2B";ink=Red;hover="#60413D";h=34;padding=9;break;
                case "link": ink=Rust;hover=Peach;break;
            }
            var t=T(label,sz,ink,kind!="ghost");
            t.TextAlignment=TextAlignment.Center;
            var b=Clickable(t,label,action,fill,hover,kind=="primary"?13:10,edge,padding,4);
            b.MinHeight=h;
            return b;
        }
        internal static Button Glyph(string name,string data,Action action) {
            var shape=new System.Windows.Shapes.Path {Data=Geometry.Parse(data), Stroke=B(Quiet),
                StrokeThickness=1.7, StrokeLineJoin=PenLineJoin.Round,StrokeStartLineCap=PenLineCap.Round,
                StrokeEndLineCap=PenLineCap.Round,Stretch=Stretch.Uniform,Width=17,Height=17,VerticalAlignment=VerticalAlignment.Center,HorizontalAlignment=HorizontalAlignment.Center};
            var b=Clickable(shape,name,action);
            b.ToolTip=name;b.Width=34;b.Height=34;
            return b;
        }
        internal static void Copy(string text,Action<string> notify,string success,string error) {
            try { Clipboard.SetText(text);notify(success); }
            catch {notify(error);}
        }
    }
}
