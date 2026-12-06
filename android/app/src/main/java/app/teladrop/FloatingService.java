package app.teladrop;
import android.app.*;
import android.os.*;
import android.content.*;
import android.content.pm.ServiceInfo;
import android.graphics.*;
import android.provider.Settings;
import android.view.*;

import org.json.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class FloatingService extends Service implements MediaMonitor.Sink {
 private static FloatingService active;
 static void connectionChanged(){FloatingService s=active;if(s!=null)s.main.post(()->{s.generation.incrementAndGet();s.preparedId=null;s.preparing=false;s.pcState=null;if(s.uri!=null&&!s.sent)s.prepare();else if(s.monitor!=null)s.monitor.start();});}
 static void mediaAccessChanged(){FloatingService s=active;if(s!=null)s.main.post(()->{if(s.monitor!=null)s.monitor.start();});}
 private final SharedPreferences.OnSharedPreferenceChangeListener themeListener=(prefs,key)->{
  if("theme".equals(key)){int color=AppTheme.cached(this);if(this.bubble!=null)this.bubble.setThemeColor(color);if(this.token!=null)this.token.setThemeColor(color);}
 };
 private final java.util.Set<TransferMap> retiringMaps=new java.util.HashSet<>();
 private WindowManager manager;private EdgeHandle bubble,token;
 private WindowManager.LayoutParams tokenParams;
 private int rawOffsetY;private float touchRawX,touchRawY;
 private int dp(float n){return Math.round(n*getResources().getDisplayMetrics().density);}
 private boolean readyToPick(){return !casting&&(receivedId!=null&&uri==null||!sent&&(castUi||preparedId!=null&&SystemClock.elapsedRealtime()-preparedAt<9*60*1000));}
 private float orbX,orbY,aimX,aimY,velocityX,velocityY;
 private long lastFrame;
 private boolean followScheduled;
 private final Runnable follow=new Runnable(){public void run(){
  followScheduled=false;if(token==null)return;
  long now=SystemClock.uptimeMillis();
  float dt=Math.min(64,Math.max(1,now-lastFrame));lastFrame=now;
  // Exact critically damped spring step, independent of display refresh rate.
  float seconds=dt/1000f,frequency=43f,decay=(float)Math.exp(-frequency*seconds);
  float offsetX=orbX-aimX,offsetY=orbY-aimY;
  float forceX=velocityX+frequency*offsetX,forceY=velocityY+frequency*offsetY;
  orbX=aimX+(offsetX+forceX*seconds)*decay;orbY=aimY+(offsetY+forceY*seconds)*decay;
  velocityX=(velocityX-frequency*forceX*seconds)*decay;velocityY=(velocityY-frequency*forceY*seconds)*decay;
  boolean settled=Math.hypot(orbX-aimX,orbY-aimY)<.5f&&Math.hypot(velocityX,velocityY)<dp(8);
  if(settled||!android.animation.ValueAnimator.areAnimatorsEnabled()){
   orbX=aimX;orbY=aimY;velocityX=velocityY=0;settled=true;
  }
  token.setPull(velocityX*.018f,velocityY*.018f);
  tokenParams.x=Math.round(orbX)-tokenParams.width/2;
  tokenParams.y=Math.round(orbY)-tokenParams.height/2;
  manager.updateViewLayout(token,tokenParams);
  if(!settled)scheduleFollow();
 }};
 private void scheduleFollow(){if(token!=null&&!followScheduled){followScheduled=true;token.postOnAnimation(follow);}}
 private void liftToken(float x,float y){
  if(token!=null||!readyToPick())return;
  token=new EdgeHandle(this);token.stage(EdgeHandle.TOKEN);
  tokenParams=new WindowManager.LayoutParams(dp(46),dp(46),WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
    WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE|WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,PixelFormat.TRANSLUCENT);
  tokenParams.gravity=Gravity.TOP|Gravity.LEFT;
  orbX=params.x+dp(EdgeHandle.READY_CENTER);orbY=params.y+params.height/2f;
  tokenParams.x=Math.round(orbX)-tokenParams.width/2;tokenParams.y=Math.round(orbY)-tokenParams.height/2;
  try{manager.addView(token,tokenParams);}catch(RuntimeException ex){token=null;return;}
  velocityX=velocityY=0;lastFrame=SystemClock.uptimeMillis()-16;
  bubble.stage(EdgeHandle.IDLE);placeToken(x,y);
 }
 private void placeToken(float x,float y){
  if(token==null)return;
  aimX=x;aimY=y-rawOffsetY-dp(21);scheduleFollow();
 }
 private void removeTokenView(View view){try{if(view.isAttachedToWindow())manager.removeViewImmediate(view);}catch(IllegalArgumentException ignored){}}
 private void releaseToken(){
  if(token==null)return;
  EdgeHandle old=token;old.removeCallbacks(follow);followScheduled=false;token=null;
  old.animate().cancel();
  if(alive)old.animate().alpha(0).scaleX(.68f).scaleY(.68f).setDuration(110).withEndAction(()->removeTokenView(old)).start();
  else removeTokenView(old);
  if(alive&&bubble!=null)bubble.stage(currentStage());
 }
private WindowManager.LayoutParams params;private TransferMap map;private MediaMonitor monitor;
 private final Handler main=new Handler(Looper.getMainLooper());private final ExecutorService network=Executors.newFixedThreadPool(2);private final AtomicInteger generation=new AtomicInteger();private final AtomicReference<JSONObject> previewPending=new AtomicReference<>();private final AtomicBoolean previewFlight=new AtomicBoolean();
 private View dismissTarget;
 private boolean overGlow;
 private void showDismissTarget(){
  if(dismissTarget!=null)return;
  WindowManager.LayoutParams lp=new WindowManager.LayoutParams(dp(48),dp(130),WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
    WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE|WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE,PixelFormat.TRANSLUCENT);
  lp.gravity=Gravity.BOTTOM|Gravity.LEFT;lp.y=dp(30);
  View glow=new View(this){
   final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
   final RadialGradient light=new RadialGradient(0,0,1,new int[]{0xfffe3648,0xc5ff2638,0x55ee1632,0x00ee1632},new float[]{0,.20f,.55f,1},Shader.TileMode.CLAMP);
   protected void onDraw(Canvas c){c.save();c.translate(0,getHeight()/2f);c.scale(getWidth(),getHeight()/2f);paint.setShader(light);c.drawCircle(0,0,1,paint);c.restore();}
  };
  glow.setContentDescription("Solte neste brilho para fechar a barra");glow.setAlpha(0);
  try{manager.addView(glow,lp);dismissTarget=glow;overGlow=false;glow.animate().alpha(.70f).setDuration(180).start();}catch(RuntimeException ignored){}
 }
 private boolean atDismiss(float x,float y){
  if(dismissTarget==null||dismissTarget.getWidth()==0)return false;
  int[] pos=new int[2];dismissTarget.getLocationOnScreen(pos);
  double nx=(x-pos[0])/dismissTarget.getWidth(),ny=(y-pos[1])*2/dismissTarget.getHeight()-1;
  return nx>=0&&nx*nx+ny*ny<=1;
 }
 private boolean updateGlow(float x,float y){
  boolean over=atDismiss(x,y);
  if(dismissTarget!=null&&over!=overGlow){overGlow=over;dismissTarget.animate().alpha(over?1f:.70f).setDuration(110).start();
   if(over)bubble.performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK);}
  return over;
 }
 private void clearDismiss(){
  if(dismissTarget!=null){manager.removeView(dismissTarget);dismissTarget=null;}
 }
 private boolean holding;
 private int prepareFailures;
 private boolean prepareFailed;
 private long nextRetry;
 private void failed(String reason){
  preparing=false;prepareFailed=true;prepareFailures++;
  nextRetry=SystemClock.elapsedRealtime()+(prepareFailures==1?5000:15000);
  status=reason;paintBubble();
 }
 private String lastSentIdentity;
 private String sourceApp=null,manualBaseline=null;
 private String uri=null,title="Vídeo",preparedId=null,status="Aguardando um vídeo",identity=null,previewKey=null;private JSONObject pcState;private long preparedAt=0,sharedAt=0;private boolean alive=true,casting=false,manual=false,dragging=false,preparing=false,sent=false;
 private final Runnable connectionPulse=new Runnable(){public void run(){if(!alive)return;Connection c=Connection.saved(FloatingService.this);if(c!=null)network.execute(()->{try{c.register(FloatingService.this);}catch(Exception ignored){}});fetchState();main.postDelayed(this,15000);}};
 private final Runnable previewHeartbeat=new Runnable(){public void run(){if(alive&&dragging&&map!=null){previewKey=null;preview(map.currentTarget());main.postDelayed(this,1000);}}};
 @Override public void onCreate(){super.onCreate();if(!Settings.canDrawOverlays(this)){stopSelf();return;}active=this;getSharedPreferences("ui",0).registerOnSharedPreferenceChangeListener(themeListener);
  NotificationManager nm=getSystemService(NotificationManager.class);nm.createNotificationChannel(new NotificationChannel("floating","Controle flutuante",NotificationManager.IMPORTANCE_LOW));
  Intent open=new Intent(this,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP);PendingIntent content=PendingIntent.getActivity(this,1,open,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);PendingIntent stop=PendingIntent.getService(this,2,new Intent(this,FloatingService.class).setAction("STOP"),PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
  Notification n=new Notification.Builder(this,"floating").setSmallIcon(R.drawable.ic_notification).setContentTitle("TelaDrop — celular para PC").setContentText("Segure a bolha para escolher a tela do PC.").setContentIntent(content).setOngoing(true).addAction(new Notification.Action.Builder(null,"Ocultar botao",stop).build()).build();
  if(Build.VERSION.SDK_INT>=34)startForeground(1,n,ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);else startForeground(1,n);
  manager=(WindowManager)getSystemService(WINDOW_SERVICE);params=new WindowManager.LayoutParams(dp(57),dp(64),WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE|WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL,PixelFormat.TRANSLUCENT);params.gravity=Gravity.TOP|Gravity.LEFT;params.x=0;params.y=160;
  bubble=new EdgeHandle(this);paintBubble();
  GestureDetector gestures=new GestureDetector(this,new GestureDetector.SimpleOnGestureListener(){
   @Override public boolean onDown(MotionEvent e){return true;}
   @Override public void onLongPress(MotionEvent e){
    bubble.performHapticFeedback(HapticFeedbackConstants.LONG_PRESS);
    if(map==null)showMap();
    holding=map!=null;
    if(holding){map.hold(readyToPick());showDismissTarget();liftToken(touchRawX,touchRawY);}
   }
   @Override public boolean onSingleTapConfirmed(MotionEvent e){
    if(prepareFailed){toast(status);if(!sent&&!casting&&!preparing)prepare();}else if(uri==null){toast(status);}
    return true;
   }
   @Override public boolean onDoubleTap(MotionEvent e){
    hideMap();
    startActivity(new Intent(FloatingService.this,MainActivity.class)
      .putExtra("return_pkg",sourceApp).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP));
    return true;
   }
  });
  bubble.setOnTouchListener(new View.OnTouchListener(){
   float downX,downY;int originY;
   public boolean onTouch(View v,MotionEvent e){
    touchRawX=e.getRawX();touchRawY=e.getRawY();
    if(e.getActionMasked()==MotionEvent.ACTION_DOWN){int[] xy=new int[2];bubble.getLocationOnScreen(xy);rawOffsetY=xy[1]-params.y;}
    gestures.onTouchEvent(e);
    if(holding && map!=null){
     float x=e.getRawX(),y=e.getRawY();
     switch(e.getActionMasked()){
      case MotionEvent.ACTION_MOVE:
       placeToken(x,y);if(updateGlow(x,y))preview(null);else map.track(x,y);return true;
      case MotionEvent.ACTION_UP:
       holding=false;releaseToken();
       if(atDismiss(x,y)){clearDismiss();hideMap();stopSelf();return true;}
       clearDismiss();
       map.releaseAt(x,y);return true;
      case MotionEvent.ACTION_CANCEL:
       holding=false;clearDismiss();hideMap();queuePreview(null);return true;
     }
    }
    if(e.getActionMasked()==MotionEvent.ACTION_DOWN){
     downX=e.getRawX(); downY=e.getRawY(); originY=params.y;
    }else if(e.getActionMasked()==MotionEvent.ACTION_MOVE && map==null){
     float dx=e.getRawX()-downX,dy=e.getRawY()-downY;
     if(Math.hypot(dx,dy)>ViewConfiguration.get(FloatingService.this).getScaledTouchSlop()){
      showDismissTarget();
      if((castUi||uri!=null&&!sent||receivedId!=null)&&!casting){
       showMap();holding=map!=null;
       if(holding){map.hold(readyToPick());liftToken(e.getRawX(),e.getRawY());map.track(e.getRawX(),e.getRawY());return true;}
      }
      updateGlow(e.getRawX(),e.getRawY());
      params.x=0;params.y=originY+Math.round(dy);
      clamp();manager.updateViewLayout(bubble,params);
     }
    }
    if(e.getActionMasked()==MotionEvent.ACTION_UP||e.getActionMasked()==MotionEvent.ACTION_CANCEL){
     boolean close=e.getActionMasked()==MotionEvent.ACTION_UP&&atDismiss(e.getRawX(),e.getRawY());
     clearDismiss();if(close)stopSelf();
    }
    return true;
   }
  });
  try{manager.addView(bubble,params);}catch(Exception e){stopSelf();return;}monitor=new MediaMonitor(this,this);monitor.start();main.post(connectionPulse);
 }
 private int currentStage(){return casting||preparing?EdgeHandle.READING:readyToPick()?EdgeHandle.READY:prepareFailed?EdgeHandle.ERROR:EdgeHandle.IDLE;}
 private void paintBubble(){if(bubble==null)return;int stage=currentStage();
  bubble.stage(token==null?stage:EdgeHandle.IDLE);
  if(holding&&map!=null&&stage==EdgeHandle.READY&&token==null){map.hold(true);liftToken(touchRawX,touchRawY);}
  bubble.setContentDescription("TelaDrop. "+status+". Segure para escolher o destino. Toque duas vezes para abrir o app.");
  if(map!=null)map.text(title,status);}
 private void showMap(){if(map!=null)return;map=new TransferMap(this);map.text(title,status);if(pcState!=null)map.setState(pcState);map.setListener(new TransferMap.Listener(){public void onPreview(TransferMap.Target t){preview(t);dragging=t!=null;main.removeCallbacks(previewHeartbeat);if(dragging)main.postDelayed(previewHeartbeat,1000);}public void onDrop(TransferMap.Target t){if(preparing){toast("Preparando o vídeo. Aguarde o ✓.");return;}hideMap();queuePreview(null);drop(t);}public void onClose(){hideMap();queuePreview(null);}public void onCancel(){hideMap();queuePreview(null);}});android.util.DisplayMetrics screen=getResources().getDisplayMetrics();
  int gap=Math.round(8*screen.density);
  int width=Math.min(screen.widthPixels-2*gap,Math.round(300*screen.density));
  int height=Math.min(screen.heightPixels/2,Math.round(188*screen.density));
  WindowManager.LayoutParams lp=new WindowManager.LayoutParams(width,height,WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
    WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE|WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL|WindowManager.LayoutParams.FLAG_WATCH_OUTSIDE_TOUCH|WindowManager.LayoutParams.FLAG_HARDWARE_ACCELERATED,PixelFormat.TRANSLUCENT);
  lp.gravity=Gravity.TOP|Gravity.LEFT;
  lp.x=Math.max(gap,Math.min(params.x,screen.widthPixels-width-gap));
  int below=params.y+params.height+gap;
  lp.y=below+height<screen.heightPixels?below:Math.max(0,params.y-height-gap);
  try{
   final TransferMap opening=map;final boolean belowBubble=lp.y>=params.y;
   manager.addView(opening,lp);
   opening.setPivotX(Math.max(0,Math.min(width,touchRawX-lp.x)));
   opening.setPivotY(belowBubble?0:height);
   if(android.animation.ValueAnimator.areAnimatorsEnabled()){
    opening.setAlpha(0);opening.setScaleX(.90f);opening.setScaleY(.90f);
    opening.setTranslationY(dp(belowBubble?-14:14));
    opening.animate().alpha(1).scaleX(1).scaleY(1).translationY(0)
     .setDuration(300).setInterpolator(new android.view.animation.PathInterpolator(.18f,.85f,.22f,1f)).withLayer().start();
   }
   fetchState();}catch(Exception e){map=null;toast("Não foi possível mostrar os destinos.");}if(uri!=null&&!sent&&!preparing&&(preparedId==null||SystemClock.elapsedRealtime()-preparedAt>9*60*1000))prepare();}
 private void preview(TransferMap.Target t){if(t!=null){if(!t.key().equals(previewKey)){previewKey=t.key();try{queuePreview(new JSONObject().put("action","preview").put("monitor",t.monitor).put("area",t.area));}catch(Exception ignored){}}}else if(previewKey!=null){previewKey=null;queuePreview(null);}}
 private void removeMap(TransferMap view){
  retiringMaps.remove(view);view.animate().cancel();
  try{manager.removeView(view);}catch(RuntimeException ignored){}
 }
 private void hideMap(){
  releaseToken();clearDismiss();final TransferMap closing=map;map=null;
  holding=false;dragging=false;main.removeCallbacks(previewHeartbeat);previewKey=null;
  if(closing!=null){
   closing.setListener(null);closing.animate().cancel();
   if(alive&&android.animation.ValueAnimator.areAnimatorsEnabled()){
    retiringMaps.add(closing);
    closing.animate().alpha(0).scaleX(.96f).scaleY(.96f).translationY(closing.getPivotY()==0?-dp(7):dp(7))
     .setDuration(160).setInterpolator(new android.view.animation.PathInterpolator(.4f,0,1,1))
     .withLayer().withEndAction(()->removeMap(closing)).start();
   }else removeMap(closing);
  }
  if(!alive){for(TransferMap old:new java.util.ArrayList<>(retiringMaps))removeMap(old);}
  if(closing!=null&&alive&&monitor!=null)main.post(()->{if(alive&&map==null&&!casting)monitor.refresh();});
 }

 private void fetchState(){Connection c=Connection.saved(this);if(c==null)return;network.execute(()->{try{JSONObject state=c.state();main.post(()->{if(!alive)return;pcState=state;AppTheme.remember(this,state.optString("preview_color"));noticeReceived(state);paintBubble();if(map!=null){map.setState(state);}});}catch(Exception e){main.post(()->{if(map!=null)map.text(title,"PC indisponível. Confira a conexão.");});}});}
 @Override public void detected(String link,String name,String app){
  if(link==null){unavailable("Aguardando os dados do vídeo.");return;}
  // The app on screen wins over a session still playing in the background.
  String foreground=CastControls.foregroundApp();
  if(foreground!=null&&!foreground.equals(app)&&!manual){unavailable("Vídeo na tela · arraste para uma região.");return;}
  castUi=false;String key=app+"\n"+link;
  // Explicit shares win until sent; do not replace them with the old media session.
  if(manual){if(!sent||link.equals(manualBaseline)||link.equals(uri))return;manual=false;}
  sourceApp=app;
  if(key.equals(identity)){
   if(prepareFailed&&!sent&&!casting&&!preparing&&prepareFailures<3&&SystemClock.elapsedRealtime()>=nextRetry){prepare();return;}
   if(!sent&&preparedId!=null&&SystemClock.elapsedRealtime()-preparedAt>=9*60*1000)prepare();return;}
  if(map!=null&&identity!=null){hideMap();toast("O vídeo mudou. Segure a bolha para escolher novamente.");}prepareFailed=false;prepareFailures=0;identity=key;generation.incrementAndGet();uri=link;title=name.replace('\n',' ');if(title.length()>160)title=title.substring(0,160);preparedId=null;preparing=false;
  sent=key.equals(lastSentIdentity);
  if(sent){status="Vídeo já enviado. Aguardando o próximo vídeo.";paintBubble();return;}
  prepare();
 }
 @Override public boolean keepPaused(String link,String app){return link!=null&&(app+"\n"+link).equals(identity);}
 @Override public void unavailable(String reason){if(manual&&!sent)return;castUi=(map!=null&&castUi)||CastControls.available();if(uri!=null){generation.incrementAndGet();uri=null;preparedId=null;identity=null;preparing=false;sent=false;title="Vídeo no celular";}manual=false;prepareFailed=false;prepareFailures=0;status=castUi?"Vídeo na tela · arraste para uma região.":reason;if(castUi)title="Vídeo deste app";paintBubble();}
 private boolean castUi;
 // A video cast with the app's own Transmitir button (not via the bubble) can still be placed by dragging the bubble.
 private final java.util.Set<String> seenPlayers=new java.util.HashSet<>();private boolean seenInit;
 private String receivedId;private long receivedAt,lastBubbleCastAt=-60000;
 private void noticeReceived(JSONObject state){
  JSONArray list=state.optJSONArray("players");java.util.Set<String> now=new java.util.HashSet<>();String fresh=null;
  long clock=SystemClock.elapsedRealtime();
  if(list!=null)for(int i=0;i<list.length();i++){
   JSONObject p=list.optJSONObject(i);if(p==null)continue;String id=p.optString("id");now.add(id);
   if(seenInit&&!seenPlayers.contains(id)&&"dlna".equals(p.optString("platform"))&&clock-lastBubbleCastAt>30000)fresh=id;
  }
  seenPlayers.clear();seenPlayers.addAll(now);seenInit=true;
  if(receivedId!=null&&(!now.contains(receivedId)||clock-receivedAt>60000)){receivedId=null;if(uri==null&&!castUi)status="Aguardando um vídeo.";}
  if(fresh!=null&&uri==null&&!casting){receivedId=fresh;receivedAt=clock;title="Vídeo transmitido";status="Vídeo recebido no PC · arraste a bolha para escolher a região.";}
 }
 private void moveReceived(TransferMap.Target t){
  if(t.occupied){toast("Escolha uma região livre.");return;}
  final String id=receivedId;final Connection c=Connection.saved(this);if(c==null)return;
  receivedId=null;paintBubble();
  network.execute(()->{try{c.command(new JSONObject().put("action","move").put("id",id).put("monitor",t.monitor).put("area",t.area));toast("Vídeo movido.");}
   catch(Exception e){toast(e.getMessage()==null?"Não foi possível mover o vídeo.":e.getMessage());}});
 }private int handoffGeneration;
 private boolean externalVideo;
 private void shared(String link){castUi=false;if(link!=null&&link.matches("https?://([^/]+\\.)?twitch\\.tv/.*"))sourceApp="tv.twitch.android.app";if(MediaLink.http(link)==null){toast("Link compartilhado invalido.");return;}prepareFailures=0;prepareFailed=false;manualBaseline=uri;manual=true;sharedAt=SystemClock.elapsedRealtime();identity="shared:"+link;uri=link;title="Video compartilhado";preparedId=null;sent=false;prepare();}
 private void prepare(){Connection c=Connection.saved(this);if(c==null){failed("Conecte ao PC pelo QR Code.");return;}if(uri==null)return;final String link=uri;final boolean directStream=manual?externalVideo:MediaLink.castApp(sourceApp);final int gen=generation.incrementAndGet();preparedId=null;prepareFailed=false;preparing=true;sent=false;status="Preparando vídeo em segundo plano…";paintBubble();network.execute(()->{String jobId=null;try{JSONObject request=new JSONObject().put("action","prepare");
   if(link.startsWith("metadata:"))request.put("youtube_metadata",new JSONObject(link.substring(9)));
   else {request.put("uri",link);if(directStream)request.put("mode","direct");}
   JSONObject submit=c.command(request);jobId=submit.getString("job_id");long deadline=SystemClock.elapsedRealtime()+85000;while(alive&&generation.get()==gen&&SystemClock.elapsedRealtime()<deadline){JSONObject j=c.job(jobId);String st=j.optString("status");if("done".equals(st)){final String id=j.getString("prepared_id");main.post(()->{if(!alive||generation.get()!=gen)return;preparedId=id;prepareFailures=0;prepareFailed=false;preparing=false;preparedAt=SystemClock.elapsedRealtime();status="Vídeo detectado · Segure e arraste até a região.";paintBubble();fetchState();});return;}if("error".equals(st)||"cancelled".equals(st))throw new Exception(j.optString("message","Falha ao preparar o vídeo."));Thread.sleep(450);}if(jobId!=null)c.command(new JSONObject().put("action","cancel_job").put("job_id",jobId));main.post(()->{if(alive&&generation.get()==gen){failed("O PC demorou para preparar o vídeo.");}});}catch(Exception e){main.post(()->{if(alive&&generation.get()==gen){if(monitor!=null)monitor.lookupFailed(link);failed(e.getMessage()==null?"Falha ao preparar o vídeo no PC.":e.getMessage());}});}});}
 private void drop(TransferMap.Target t){if(t==null||casting)return;if(receivedId!=null&&uri==null){moveReceived(t);return;}if(castUi&&uri==null){castToReceiver(t);return;}if(uri==null||sent){toast(sent?"Vídeo já enviado. Escolha outro vídeo.":status);return;}if(t.occupied){String old=null;JSONArray ps=pcState==null?null:pcState.optJSONArray("players");if(ps!=null)for(int i=0;i<ps.length();i++){JSONObject p=ps.optJSONObject(i);if(p!=null&&t.monitor.equals(p.optString("monitor"))&&t.area.equals(p.optString("area")))old=p.optString("id");}if(old==null||old.isEmpty()){toast("Escolha a região exata do vídeo que deseja substituir.");return;}final String replace=old;final int gen=generation.get();AlertDialog dialog=new AlertDialog.Builder(this).setTitle("Substituir vídeo?").setMessage("O novo vídeo vai ocupar esta região.").setNegativeButton("Cancelar",null).setPositiveButton("Substituir",(d,w)->{if(gen==generation.get())cast(t,replace);else toast("O vídeo mudou. Selecione novamente.");}).create();dialog.getWindow().setType(WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY);dialog.show();return;}cast(t,null);}
 private void openAfterCast(final TransferMap.Target target,final String pkg){
  final int expected=handoffGeneration;final Connection c=Connection.saved(this);if(c==null)return;
  network.execute(()->{
   long until=SystemClock.uptimeMillis()+12000;
   while(alive&&handoffGeneration==expected&&SystemClock.uptimeMillis()<until){
    try{
     JSONArray videos=c.state().optJSONArray("players");
     if(videos!=null)for(int i=0;i<videos.length();i++){
      JSONObject video=videos.optJSONObject(i);
      if(video==null||!target.monitor.equals(video.optString("monitor"))||!target.area.equals(video.optString("area"))||!video.optBoolean("playing"))continue;
      if(!video.optBoolean("independent"))c.command(new JSONObject().put("action","take_over").put("id",video.getString("id")));
      main.post(()->{if(alive&&handoffGeneration==expected)MediaHandoff.open(this,pkg,false);});return;
     }
     Thread.sleep(300);
    }catch(InterruptedException stopped){Thread.currentThread().interrupt();return;}
    catch(Exception ignored){try{Thread.sleep(300);}catch(InterruptedException stopped){return;}}
   }
  });
 }
 private void castToReceiver(TransferMap.Target target){
  handoffGeneration++;lastBubbleCastAt=SystemClock.elapsedRealtime();
  final String visiblePackage=CastControls.active==null?null:CastControls.active.sourcePackage();
  final String transferredPackage=visiblePackage!=null?visiblePackage:MediaLink.castApp(sourceApp)?sourceApp:null;
  CastControls controls=CastControls.active;Connection pc=Connection.saved(this);
  if(controls==null||pc==null){toast("Ative \"TelaDrop — transmitir pela bolha\" na acessibilidade e conecte ao PC.");return;}
  if(target.occupied){toast("Escolha uma região livre.");return;}
  String ticket=java.util.UUID.randomUUID().toString();casting=true;paintBubble();
  controls.begin(new CastControls.Listener(){
   public void failed(String message){casting=false;paintBubble();toast(message);}
   public void receiverReady(){network.execute(()->{
    try{
     pc.command(new JSONObject().put("action","cast_destination").put("ticket",ticket).put("monitor",target.monitor).put("area",target.area));
     main.post(()->{if(!alive)return;casting=false;
      if(controls.choose()){toast("Enviando para o PC…");openAfterCast(target,transferredPackage);}
      else {toast("A lista de transmissão mudou antes da confirmação. Tente de novo.");network.execute(()->{try{pc.command(new JSONObject().put("action","cast_cancel").put("ticket",ticket));}catch(Exception ignored){}});}
      paintBubble();
     });
    }catch(Exception e){main.post(()->{controls.end(null);if(alive)failed(e.getMessage()==null?"Falha ao reservar a região no PC.":e.getMessage());});}
   });}
  });
 }
 private void cast(TransferMap.Target t,String replace){if(casting||sent||uri==null)return;lastBubbleCastAt=SystemClock.elapsedRealtime();if(preparedId==null||SystemClock.elapsedRealtime()-preparedAt>=9*60*1000){toast(uri==null?status:"Preparando o vídeo. Aguarde um instante.");if(uri!=null&&!preparing)prepare();return;}Connection c=Connection.saved(this);if(c==null){toast("Conecte ao PC primeiro.");return;}final String id=preparedId;final int castGeneration=generation.get();final String castIdentity=identity;final String transferredPackage=sourceApp;casting=true;status="Abrindo na região escolhida…";paintBubble();network.execute(()->{try{JSONObject command=new JSONObject().put("action","play_prepared").put("prepared_id",id).put("monitor",t.monitor).put("area",t.area);if(replace!=null)command.put("replace_id",replace);c.command(command);main.post(()->{if(!alive)return;casting=false;lastSentIdentity=castIdentity;if(generation.get()==castGeneration){preparedId=null;sent=true;status="Vídeo enviado. Aguardando o próximo vídeo.";}paintBubble();toast("Vídeo aberto no PC.");fetchState();monitor.refresh();MediaHandoff.open(this,transferredPackage,true);});}catch(Exception e){main.post(()->{if(!alive)return;casting=false;if(generation.get()==castGeneration){status=e.getMessage()==null?"Falha ao abrir o vídeo no PC.":e.getMessage();preparedId=null;paintBubble();toast(status);}});}});}
 private void queuePreview(JSONObject value){if(value==null)try{value=new JSONObject().put("action","cancel");}catch(Exception ignored){return;}previewPending.set(value);if(!previewFlight.compareAndSet(false,true))return;network.execute(()->{try{for(;;){JSONObject d=previewPending.getAndSet(null);if(d==null)break;Connection c=Connection.saved(this);if(c!=null)try{c.command(d);}catch(Exception ignored){}}}finally{previewFlight.set(false);JSONObject next=previewPending.getAndSet(null);if(next!=null&&alive)queuePreview(next);}});}
 private void toast(String text){main.post(()->{if(alive)android.widget.Toast.makeText(this,text,android.widget.Toast.LENGTH_LONG).show();});}
 private void clamp(){android.util.DisplayMetrics d=getResources().getDisplayMetrics();params.x=Math.max(0,Math.min(params.x,d.widthPixels-params.width));params.y=Math.max(0,Math.min(params.y,d.heightPixels-params.height-48));}
 @Override public int onStartCommand(Intent i,int flags,int startId){if(i!=null){if("STOP".equals(i.getAction()))stopSelf();else if("PREPARE_SHARED".equals(i.getAction())){externalVideo=i.getBooleanExtra("external_video",false);shared(i.getStringExtra("uri"));}else if("REFRESH_MEDIA".equals(i.getAction())&&monitor!=null)monitor.start();}return START_NOT_STICKY;}
 @Override public void onDestroy(){getSharedPreferences("ui",0).unregisterOnSharedPreferenceChangeListener(themeListener);if(CastControls.active!=null)CastControls.active.end(null);clearDismiss();alive=false;generation.incrementAndGet();if(active==this)active=null;if(monitor!=null)monitor.stop();main.removeCallbacksAndMessages(null);hideMap();if(manager!=null&&bubble!=null)try{manager.removeView(bubble);}catch(Exception ignored){}network.shutdownNow();stopForeground(STOP_FOREGROUND_REMOVE);super.onDestroy();}
 @Override public IBinder onBind(Intent i){return null;}
}
