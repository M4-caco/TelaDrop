package app.flowlink.companion;

import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.*;
import android.os.SystemClock;
import android.view.View;
import android.view.animation.OvershootInterpolator;

/** Sample each finish directly from the reference. Paths mask the phone behind it. */
final class EdgeHandle extends View {
 static final int IDLE=0,READING=1,READY=2,ERROR=3,TOKEN=4;
 static final float SCALE=.32f, READY_CENTER=111*SCALE;
 private static Bitmap reference;
 private final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG|Paint.FILTER_BITMAP_FLAG);
 private final Path outline=new Path();
 private final Matrix matrix=new Matrix();
 private final BitmapShader shader;
 private final float density;
 private float reveal=0,ready=0,stretch,angle;
 private int stage=IDLE;
 private ValueAnimator motion;
 private long readingAt;
 private final Path glyph=new Path();
 private final Paint light=new Paint(Paint.ANTI_ALIAS_FLAG);
 private ColorMatrixColorFilter glassTint;
 private int themeColor;
 void setThemeColor(int color){
  if(color==themeColor)return;
  themeColor=color;
  // Red minus green is the pigment in the reference; green carries its neutral highlights.
  float[] matrix=new float[20];
  int[] channels={Color.red(color),Color.green(color),Color.blue(color)};
  for(int i=0;i<3;i++){
   float pigment=channels[i]/255f;
   matrix[5*i]=pigment;matrix[5*i+1]=1-pigment;
  }
  matrix[18]=1;
  glassTint=new ColorMatrixColorFilter(matrix);
  int glint=AppTheme.tint(color,Color.WHITE,.55f)&0x00ffffff;
  light.setShader(new RadialGradient(0,0,1,new int[]{0x48000000|glint,glint},null,Shader.TileMode.CLAMP));
  invalidate();
 }
 private boolean moving(){return ValueAnimator.areAnimatorsEnabled();}
 private final Runnable finish=()->{if(stage==READY)animateShape(1,1);};
 EdgeHandle(Context c){
  super(c);density=getResources().getDisplayMetrics().density;
  if(reference==null){
   BitmapFactory.Options options=new BitmapFactory.Options();options.inMutable=true;
   reference=BitmapFactory.decodeResource(getResources(),R.drawable.overlay_reference,options);
   // Rebuild the red surface beneath the baked-in glyphs once, preserving its rim.
   clearMark(reference,489,232,536,249);
   clearMark(reference,902,215,958,258);
   clearMark(reference,1331,214,1388,257);
  }
  setThemeColor(AppTheme.cached(c));
  shader=new BitmapShader(reference,Shader.TileMode.CLAMP,Shader.TileMode.CLAMP);
 }
 private static void clearMark(Bitmap b,int left,int top,int right,int bottom){
  for(int x=left;x<=right;x++){
   int a=b.getPixel(x,top-1),z=b.getPixel(x,bottom+1);
   for(int y=top;y<=bottom;y++){
    float f=(y-top+1f)/(bottom-top+2);
    int original=b.getPixel(x,y);
    float weight=Math.min(1f,Math.min(x-left+1,right-x+1)*.25f);
    int r=channel(Color.red(original),Color.red(a),Color.red(z),f,weight);
    int g=channel(Color.green(original),Color.green(a),Color.green(z),f,weight);
    int blue=channel(Color.blue(original),Color.blue(a),Color.blue(z),f,weight);
    b.setPixel(x,y,Color.rgb(r,g,blue));
   }
  }
 }
 private static int channel(int old,int a,int b,float f,float weight){return Math.round(old+weight*(a+f*(b-a)-old));}
 void setPull(float dx,float dy){
  stretch=Math.min(.12f,(float)Math.hypot(dx,dy)/(density*190));
  angle=(float)Math.toDegrees(Math.atan2(dy,dx));invalidate();
 }
 void stage(int next){
  if(stage==next)return;
  int previous=stage;stage=next;removeCallbacks(finish);
  if(next==READING||next==READY&&previous!=READING)readingAt=SystemClock.uptimeMillis();
  if(next==TOKEN){invalidate();return;}
  if(next==READY){
   long delay=previous==READING?Math.max(0,540-(SystemClock.uptimeMillis()-readingAt)):540;
   if(!moving())delay=0;
   if(delay>0){animateShape(1,0);postDelayed(finish,delay);}else finish.run();
  }else{
   animateShape(next==IDLE?0:1,0);
  }
 }
 private void animateShape(float target,float targetReady){
  if(motion!=null)motion.cancel();
  final float start=reveal,old=ready;
  motion=ValueAnimator.ofFloat(0,1);motion.setDuration(targetReady>old?440:345);
  motion.setInterpolator(new OvershootInterpolator(.28f));
  motion.addUpdateListener(a->{float t=(float)a.getAnimatedValue();
   reveal=start+(target-start)*t;ready=old+(targetReady-old)*t;invalidate();});
  motion.start();
 }
 @Override protected void onDetachedFromWindow(){removeCallbacks(finish);if(motion!=null)motion.cancel();super.onDetachedFromWindow();}
 private void sample(Canvas c,Path path,float left,float center,int alpha){
  matrix.setTranslate(-left,-center);shader.setLocalMatrix(matrix);
  paint.setColorFilter(glassTint);paint.setShader(shader);paint.setColor(Color.WHITE);paint.setAlpha(alpha);c.drawPath(path,paint);paint.setShader(null);paint.setColorFilter(null);
 }
 private void bulb(Canvas c,boolean checked,float width,float height,int alpha){
  if(alpha==0)return;
  c.save();c.scale(width/(checked?163:114),height/(checked?52:35));
  outline.reset();outline.moveTo(0,-40);
  if(checked){
   outline.cubicTo(1,-4,40,2,64,-27);
   outline.cubicTo(98,-75,163,-51,163,0);
   outline.cubicTo(163,50,100,74,64,29);
   outline.cubicTo(39,-1,2,9,0,42);
  }else{
   outline.cubicTo(1,-7,35,1,51,-19);
   outline.cubicTo(75,-52,114,-34,114,0);
   outline.cubicTo(114,33,76,50,52,22);
   outline.cubicTo(35,4,2,6,0,40);
  }
  outline.close();sample(c,outline,checked?819:434,checked?236:240,alpha);c.restore();
 }
 private void check(Canvas c,float cx,float progress,int alpha){
  if(progress<=0||alpha<=0)return;
  paint.setColor(Color.WHITE);paint.setAlpha(alpha);paint.setStyle(Paint.Style.STROKE);
  paint.setStrokeCap(Paint.Cap.ROUND);paint.setStrokeJoin(Paint.Join.ROUND);paint.setStrokeWidth(6.4f);
  float first=Math.min(1,progress/.34f),second=Math.max(0,(progress-.34f)/.66f);
  glyph.reset();glyph.moveTo(cx-19,0);glyph.lineTo(cx-19+13*first,13*first);
  if(second>0)glyph.lineTo(cx-6+27*second,13-27*second);
  c.drawPath(glyph,paint);paint.setStyle(Paint.Style.FILL);
 }
 private static float unit(float f){return Math.max(0,Math.min(1,f));}
 private void indicators(Canvas c,float width,float height,float opacity,float mix,boolean anim){
  float phase=anim?(SystemClock.uptimeMillis()-readingAt)%2160/2160f*6.283185f:0;
  float cx=width*(.693f-.012f*mix);
  int dotAlpha=Math.round(255*opacity*(1-unit(mix/.58f)));
  if(dotAlpha>0){
   for(int i=0;i<3;i++){
    float wave=anim?(float)Math.sin(phase*2-i*.92f):0;
    paint.setColor(Color.WHITE);paint.setAlpha(Math.round(dotAlpha*(.88f+.12f*wave)));
    c.drawCircle(cx+(i-1)*15*opacity,-4*wave*opacity,(4.4f+.55f*wave)*opacity,paint);
   }
   // A slow shift in reflected light gives the glass a liquid interior.
   c.save();c.translate(cx+(float)Math.sin(phase)*width*.07f,height*.40f);
   c.scale(width*.16f,height*.25f);light.setAlpha(Math.round(125*opacity*(1-mix)));
   c.drawCircle(0,0,1,light);c.restore();
  }
  check(c,cx,unit((mix-.17f)/.83f),Math.round(255*opacity));
 }
 @Override protected void onDraw(Canvas c){
  super.onDraw(c);c.save();c.translate(0,getHeight()/2f);c.scale(density*SCALE,density*SCALE);
  if(stage==TOKEN){
   float x=getWidth()/(2*density*SCALE);c.translate(x,0);c.rotate(angle);c.scale(1+stretch,1-stretch*.65f);c.rotate(-angle);
   outline.reset();outline.addOval(-51,-50,51,50,Path.Direction.CW);sample(c,outline,1360,235,255);check(c,0,1,255);
  }else{
   float opacity=Math.max(0,Math.min(1,reveal)),mix=Math.max(0,Math.min(1,ready));
   paint.setColor(Color.argb(Math.round(155*(1-opacity)),255,255,255));
   c.drawRoundRect(1,-19,5,19,2,2,paint);
   if(opacity>0){
    float width=4+reveal*(110+49*ready),height=19+reveal*(16+17*ready);
    boolean anim=moving();
    if(anim&&(stage==READING||stage==READY&&ready<1)){
     float wave=(float)Math.sin((SystemClock.uptimeMillis()-readingAt)*Math.PI/1080)*(1-mix)*opacity;
     width*=1+.024f*wave;height*=1-.018f*wave;
     postInvalidateOnAnimation();
    }
    bulb(c,false,width,height,Math.round(255*opacity*(1-mix)));
    bulb(c,true,width,height,Math.round(255*opacity*mix));
    if(stage!=ERROR)indicators(c,width,height,opacity,mix,anim);
    if(stage==ERROR){paint.setColor(0xff8c202c);c.drawCircle(79,0,23,paint);paint.setColor(Color.WHITE);paint.setTextAlign(Paint.Align.CENTER);paint.setTextSize(32);c.drawText("!",79,11,paint);}
   }
  }
  c.restore();
 }
}
