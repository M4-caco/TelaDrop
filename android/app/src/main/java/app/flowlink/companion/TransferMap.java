package app.flowlink.companion;
import android.content.Context;
import android.graphics.*;
import android.view.View;
import android.view.MotionEvent;
import org.json.*;
import java.util.*;

final class TransferMap extends View {
 interface Listener {void onDrop(Target t);void onPreview(Target t);void onCancel();void onClose();}
 private Listener listener;void setListener(Listener value){listener=value;}
 @Override public boolean onTouchEvent(MotionEvent e){
  if(listener==null)return true;
  if(e.getActionMasked()==MotionEvent.ACTION_OUTSIDE){listener.onCancel();return true;}
  if(e.getActionMasked()==MotionEvent.ACTION_UP){
   if(OverlayGeometry.closeContains(getWidth(),density,e.getX(),e.getY())){listener.onClose();return true;}
   Target t=hitRaw(e.getRawX(),e.getRawY());if(t!=null)listener.onDrop(t);else listener.onPreview(null);return true;
  }
  if(e.getActionMasked()==MotionEvent.ACTION_DOWN||e.getActionMasked()==MotionEvent.ACTION_MOVE){
   overX=OverlayGeometry.closeContains(getWidth(),density,e.getX(),e.getY());
   listener.onPreview(overX?null:hitRaw(e.getRawX(),e.getRawY()));invalidate();return true;
  }
  if(e.getActionMasked()==MotionEvent.ACTION_CANCEL){overX=false;listener.onPreview(null);invalidate();}
  return true;
 }

 private boolean held,overX;private float touchX,touchY;
 void hold(boolean hasVideo){held=hasVideo;invalidate();}
 boolean overClose(float rawX,float rawY){
  int[] origin=new int[2];getLocationOnScreen(origin);
  float x=(rawX-origin[0])/Math.max(.01f,getScaleX()),y=(rawY-origin[1])/Math.max(.01f,getScaleY());
  return OverlayGeometry.closeContains(getWidth(),density,x,y);
 }
 void track(float x,float y){
  int[] origin=new int[2];getLocationOnScreen(origin);
  touchX=x-origin[0];touchY=y-origin[1];overX=overClose(x,y);
  Target t=hitRaw(x,y);
  if(listener!=null)listener.onPreview(t);
 }
 void releaseAt(float x,float y){
  if(overClose(x,y)){held=false;overX=false;if(listener!=null)listener.onClose();invalidate();return;}
  Target t=hitRaw(x,y);held=false;overX=false;
  if(t!=null&&listener!=null)listener.onDrop(t);
  else if(listener!=null)listener.onPreview(null);
  invalidate();
 }
 static final class Target {final String monitor,area;final RectF box;final boolean occupied;Target(String m,String a,RectF b,boolean o){monitor=m;area=a;box=b;occupied=o;}String key(){return monitor+":"+area;}}
 private JSONObject state;private final Paint paint=new Paint(3);private final List<Target> cells=new ArrayList<>();private final List<RectF> screens=new ArrayList<>();private final List<String> mids=new ArrayList<>();private float lastRawX,lastRawY;private boolean touched=false;Target currentTarget(){return target;}private Target target;private String title="Video",status="Lendo monitores…";private final float density;
 TransferMap(Context c){super(c);density=getResources().getDisplayMetrics().density;setContentDescription("Destinos MultiClean. Toque ou arraste para uma regiao.");}
 void setState(JSONObject s){state=s;build();if(touched)hitRaw(lastRawX,lastRawY);invalidate();}void text(String t,String s){title=t;status=s;invalidate();}
 Target hitRaw(float x,float y){lastRawX=x;lastRawY=y;touched=true;int[] origin=new int[2];getLocationOnScreen(origin);float xx=(x-origin[0])/Math.max(.01f,getScaleX()),yy=(y-origin[1])/Math.max(.01f,getScaleY());Target t=null;for(int i=0;i<screens.size();i++){RectF b=screens.get(i);if(!b.contains(xx,yy))continue;float nx=(xx-b.left)/b.width(),ny=(yy-b.top)/b.height();String mid=mids.get(i);if(Math.abs(nx-.5)<.13&&Math.abs(ny-.5)<.13)t=new Target(mid,"full",b,occupied(mid,"full"));else for(Target cell:cells)if(cell.monitor.equals(mid)&&cell.box.contains(xx,yy)){t=cell;break;}break;}target=t;invalidate();return t;}
 @Override protected void onSizeChanged(int w,int h,int ow,int oh){build();}
 private static int[] grid(String s){switch(s){case "full":return new int[]{1,1};case "2h":return new int[]{2,1};case "3h":return new int[]{3,1};case "2v":return new int[]{1,2};case "3v":return new int[]{1,3};default:return new int[]{2,2};}}
 private void build(){cells.clear();screens.clear();mids.clear();if(state==null||getWidth()==0)return;JSONArray ms=state.optJSONArray("monitors");if(ms==null||ms.length()==0)return;float minX=Float.MAX_VALUE,minY=Float.MAX_VALUE,maxX=-Float.MAX_VALUE,maxY=-Float.MAX_VALUE;for(int i=0;i<ms.length();i++){JSONObject m=ms.optJSONObject(i);JSONArray r=m.optJSONArray("rect");if(r==null||r.length()!=4)continue;float x=r.optInt(0),y=r.optInt(1),w=r.optInt(2),h=r.optInt(3);minX=Math.min(minX,x);minY=Math.min(minY,y);maxX=Math.max(maxX,x+w);maxY=Math.max(maxY,y+h);}if(maxX<=minX||maxY<=minY)return;float pad=16*density,availW=getWidth()-2*pad,availH=Math.max(1,getHeight()-86*density);float scale=Math.min(availW/(maxX-minX),availH/(maxY-minY));float left=(getWidth()-(maxX-minX)*scale)/2,top=46*density+(availH-(maxY-minY)*scale)/2;for(int i=0;i<ms.length();i++){JSONObject m=ms.optJSONObject(i);JSONArray r=m.optJSONArray("rect");if(r==null)continue;RectF b=new RectF(left+(r.optInt(0)-minX)*scale,top+(r.optInt(1)-minY)*scale,left+(r.optInt(0)+r.optInt(2)-minX)*scale,top+(r.optInt(1)+r.optInt(3)-minY)*scale);String mid=m.optString("id");screens.add(b);mids.add(mid);JSONObject layouts=m.optJSONObject("layouts");
 JSONArray boxes=layouts==null?null:layouts.optJSONArray(m.optString("grid"));
 if(boxes!=null){
  for(int n=0;n<boxes.length();n++){
   JSONArray coords=boxes.optJSONArray(n);
   if(coords==null||coords.length()!=4)continue;
   float x=(float)coords.optDouble(0),y=(float)coords.optDouble(1);
   float w=(float)coords.optDouble(2),h=(float)coords.optDouble(3);
   String area=boxes.length()==1?"full":String.valueOf(n);
   RectF cell=new RectF(b.left+x*b.width(),b.top+y*b.height(),b.left+(x+w)*b.width(),b.top+(y+h)*b.height());
   cells.add(new Target(mid,area,cell,occupied(mid,area)));
  }
  continue;
 }
 int[] g=grid(m.optString("grid"));for(int j=0;j<g[1];j++)for(int k=0;k<g[0];k++){String area=g[0]*g[1]==1?"full":String.valueOf(j*g[0]+k);cells.add(new Target(mid,area,new RectF(b.left+b.width()*k/g[0],b.top+b.height()*j/g[1],b.left+b.width()*(k+1)/g[0],b.top+b.height()*(j+1)/g[1]),occupied(mid,area)));}}}
 private boolean occupied(String mid,String area){if(state==null)return true;JSONArray ps=state.optJSONArray("players");if(ps==null)return false;for(int i=0;i<ps.length();i++){JSONObject p=ps.optJSONObject(i);if(mid.equals(p.optString("monitor"))&&(area.equals("full")||p.optString("area").equals("full")||p.optString("area").equals(area)))return true;}return false;}
 private void label(Canvas c,String text,float x,float y,int color,float size){paint.setColor(color);paint.setStyle(Paint.Style.FILL);paint.setTextSize(size*density);c.drawText(text,x,y,paint);}
 private String fit(String s,float width){paint.setTextSize(17*density);if(s==null)return "";while(s.length()>1&&paint.measureText(s)>width)s=s.substring(0,s.length()-2)+"…";return s;}
 @Override protected void onDraw(Canvas c){super.onDraw(c);int theme=AppTheme.accent(state),light=AppTheme.tint(theme,Color.WHITE,.55f);float pad=22*density;paint.setShader(new LinearGradient(0,0,getWidth(),getHeight(),new int[]{AppTheme.tint(AppTheme.accent(state),0xff10171b,.24f),0xff151b20,0xff10171b},null,Shader.TileMode.CLAMP));paint.setStyle(Paint.Style.FILL);c.drawRoundRect(0,0,getWidth(),getHeight(),16*density,16*density,paint);paint.setShader(null);label(c,held?fit("▶ "+title,getWidth()-88*density):"Escolha o destino",pad,27*density,Color.WHITE,16);paint.setStyle(Paint.Style.FILL);paint.setColor(overX?0xffbb3851:0xff593448);float closeX=OverlayGeometry.closeX(getWidth(),density),closeY=OverlayGeometry.closeY(density);
 c.drawCircle(closeX,closeY,17*density,paint);
 paint.setColor(Color.WHITE);paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(2*density);paint.setStrokeCap(Paint.Cap.ROUND);
 float arm=5*density;c.drawLine(closeX-arm,closeY-arm,closeX+arm,closeY+arm,paint);c.drawLine(closeX+arm,closeY-arm,closeX-arm,closeY+arm,paint);
 paint.setStrokeCap(Paint.Cap.BUTT);for(Target cell:cells){RectF b=new RectF(cell.box);b.inset(2*density,2*density);paint.setStyle(Paint.Style.FILL);paint.setShader(new LinearGradient(b.left,b.top,b.right,b.bottom,(theme&0xffffff)|(cell.occupied?0x65000000:0x30000000),(theme&0xffffff)|0x14000000,Shader.TileMode.CLAMP));c.drawRoundRect(b,6*density,6*density,paint);paint.setShader(null);paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(density);paint.setColor((light&0xffffff)|0x88000000);c.drawRoundRect(b,6*density,6*density,paint);}for(RectF b:screens){paint.setStyle(Paint.Style.FILL);paint.setColor(AppTheme.tint(theme,0xff111a20,.30f));float r=14*density;c.drawCircle(b.centerX(),b.centerY(),r,paint);paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(density);paint.setColor(light);c.drawCircle(b.centerX(),b.centerY(),r,paint);float cx=b.centerX(),cy=b.centerY(),a=5*density,k=2*density;Path corner=new Path();corner.moveTo(cx-a,cy-k);corner.lineTo(cx-a,cy-a);corner.lineTo(cx-k,cy-a);corner.moveTo(cx+k,cy-a);corner.lineTo(cx+a,cy-a);corner.lineTo(cx+a,cy-k);corner.moveTo(cx+a,cy+k);corner.lineTo(cx+a,cy+a);corner.lineTo(cx+k,cy+a);corner.moveTo(cx-k,cy+a);corner.lineTo(cx-a,cy+a);corner.lineTo(cx-a,cy+k);paint.setStrokeWidth(1.5f*density);c.drawPath(corner,paint);}if(target!=null){paint.setStyle(Paint.Style.FILL);paint.setColor((theme&0xffffff)|0x99000000);c.drawRoundRect(target.box,6*density,6*density,paint);paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(2*density);paint.setColor(target.occupied?0xffd28fa9:light);c.drawRoundRect(target.box,6*density,6*density,paint);}
 String hint=target!=null?(target.area.equals("full")?"Tela inteira":"Região "+(Integer.parseInt(target.area)+1))+(target.occupied?" · substituir":" · solte aqui"):held?"Solte na região ou no brilho vermelho":status;
 label(c,fit(hint,getWidth()-2*pad),pad,getHeight()-12*density,0xffe9e4ef,11);}
}
