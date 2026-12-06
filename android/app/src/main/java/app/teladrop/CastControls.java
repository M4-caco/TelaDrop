package app.teladrop;

import android.accessibilityservice.AccessibilityService;
import android.os.Handler;
import android.os.SystemClock;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityNodeInfo;
import java.util.ArrayDeque;
import java.util.Locale;

/** Acts only on the foreground video app, and only after the user drops the bubble on a PC region. */
public class CastControls extends AccessibilityService {
 static CastControls active;
 private final Handler handler=new Handler();
 private long deadline;
 private int stage;
 private boolean revealed;
 private Listener listener;
 private String pipPackage;private long pipDeadline;
 interface Listener {void receiverReady();void failed(String message);}
 private static final int CAST=1, DEVICE=2, VIDEO=3, SURFACE=4, PLAYER=5;
 @Override protected void onServiceConnected(){active=this;}
 @Override public void onAccessibilityEvent(AccessibilityEvent event){}
 @Override public void onInterrupt(){end("Seleção interrompida.");}
 @Override public void onDestroy(){end("Seleção interrompida.");active=null;super.onDestroy();}
 /** Scope is limited to the transferred app and expires after this handoff. */
 void cancelPipGuard(){pipPackage=null;handler.removeCallbacks(pipGuard);}
 void guardPictureInPicture(String pkg){
  handler.removeCallbacks(pipGuard);pipPackage=pkg;pipDeadline=SystemClock.uptimeMillis()+2800;pipGuard.run();
 }
 private final Runnable pipGuard=new Runnable(){public void run(){
  if(pipPackage==null||SystemClock.uptimeMillis()>pipDeadline){pipPackage=null;return;}
  try{for(android.view.accessibility.AccessibilityWindowInfo window:getWindows()){
   if(!window.isInPictureInPictureMode())continue;
   AccessibilityNodeInfo node=window.getRoot();
   if(node!=null&&pipPackage.equals(String.valueOf(node.getPackageName()))
      &&node.getActionList().contains(AccessibilityNodeInfo.AccessibilityAction.ACTION_DISMISS))
    node.performAction(AccessibilityNodeInfo.ACTION_DISMISS);
  }}catch(RuntimeException ignored){}
  handler.postDelayed(this,180);
 }};
 private AccessibilityNodeInfo root(){
  AccessibilityNodeInfo r=getRootInActiveWindow();
  return r!=null&&MediaLink.castApp(String.valueOf(r.getPackageName()))?r:null;
 }
 private static String norm(CharSequence s){return s==null?"":s.toString().trim().toLowerCase(Locale.ROOT);}
 private AccessibilityNodeInfo find(int type){
  AccessibilityNodeInfo root=root();if(root==null)return null;
  ArrayDeque<AccessibilityNodeInfo> nodes=new ArrayDeque<>();nodes.add(root);
  AccessibilityNodeInfo result=null;
  for(int count=0;!nodes.isEmpty()&&count<500;count++){
   AccessibilityNodeInfo n=nodes.removeFirst();
   if(n.isVisibleToUser()){
    String label=norm(n.getContentDescription()),text=norm(n.getText()),id=norm(n.getViewIdResourceName());
    id=id.substring(id.lastIndexOf('/')+1);
    boolean match=type==CAST?(label.matches("transmitir( para.*)?|cast( to.*)?|dlna")||text.matches("transmitir|cast|dlna")||id.matches("(btn_|iv_|ic_)?(dlna|cast|screen_cast|tv_cast)(_button|_btn)?")):
     type==DEVICE?(label.equals("teladrop")||text.equals("teladrop")):
     ((type!=SURFACE&&label.matches("pause|pausar|pausa"))||id.matches("(video_view|video_surface|player_view|exo_content_frame|surface_view|video_player)")||(type==SURFACE||type==VIDEO)&&norm(n.getClassName()).equals("android.view.surfaceview"));
    if(match){
     if(type!=DEVICE)return n;
     AccessibilityNodeInfo click=clickable(n);
     if(click!=null){if(result!=null&&!result.equals(click))return null;result=click;}
    }
   }
   for(int i=0;i<n.getChildCount();i++){AccessibilityNodeInfo child=n.getChild(i);if(child!=null)nodes.add(child);}
  }
  return result;
 }
 private static AccessibilityNodeInfo clickable(AccessibilityNodeInfo n){
  for(int i=0;i<4&&n!=null;i++,n=n.getParent())if(n.isEnabled()&&n.isClickable())return n;
  return null;
 }
 private boolean click(int kind){
  AccessibilityNodeInfo n=find(kind);if(n==null)return false;
  n=clickable(n);return n!=null&&n.performAction(AccessibilityNodeInfo.ACTION_CLICK);
 }
 String sourcePackage(){AccessibilityNodeInfo n=root();return n==null?null:String.valueOf(n.getPackageName());}
 static boolean available(){return active!=null&&(active.find(CAST)!=null||active.find(PLAYER)!=null);}
 static String foregroundApp(){return available()?active.sourcePackage():null;}
 private void reveal(){
  AccessibilityNodeInfo surface=find(SURFACE);if(surface==null)return;
  android.graphics.Rect box=new android.graphics.Rect();surface.getBoundsInScreen(box);
  if(box.width()<80||box.height()<60)return;
  android.graphics.Path path=new android.graphics.Path();
  path.moveTo(box.left+box.width()*.27f,box.top+box.height()*.54f);
  dispatchGesture(new android.accessibilityservice.GestureDescription.Builder().addStroke(
    new android.accessibilityservice.GestureDescription.StrokeDescription(path,0,65)).build(),null,null);
 }
 void begin(Listener callback){
  end(null);listener=callback;deadline=SystemClock.uptimeMillis()+10000;stage=0;revealed=false;step.run();
 }
 private final Runnable step=new Runnable(){public void run(){
  if(listener==null)return;
  if(SystemClock.uptimeMillis()>=deadline){end(stage==0?"Este app não mostrou um botão Transmitir. Use Compartilhar → TelaDrop.":"O TelaDrop não apareceu na lista de transmissão deste app. Ele só transmite para Chromecast? Use Compartilhar → TelaDrop.");return;}
  if(stage==0){if(click(CAST))stage=1;else if(!revealed&&root()!=null){revealed=true;reveal();}}
  if(stage==1&&find(DEVICE)!=null){stage=2;listener.receiverReady();return;}
  handler.postDelayed(this,350);
 }};
 boolean choose(){boolean ok=stage==2&&click(DEVICE);end(null);return ok;}
 void end(String why){handler.removeCallbacksAndMessages(null);Listener old=listener;listener=null;stage=0;if(old!=null&&why!=null)old.failed(why);}
}
