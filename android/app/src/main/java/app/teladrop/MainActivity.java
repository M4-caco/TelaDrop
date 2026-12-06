package app.teladrop;
import android.app.*;
import android.os.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.provider.Settings;
import android.graphics.Color;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.util.concurrent.*;
import java.io.*;

public class MainActivity extends Activity {
 private final ExecutorService network=Executors.newSingleThreadExecutor();private WebView web;private Connection connection;private String returnPkg,pendingUri;private boolean externalVideo;private boolean resumeFloating=false;private final Handler main=new Handler(Looper.getMainLooper());
 private final Runnable pulse=new Runnable(){public void run(){Connection c=Connection.saved(MainActivity.this);if(c!=null)network.execute(()->{try{c.register(MainActivity.this);}catch(Exception ignored){}});main.postDelayed(this,15000);}};
 @Override public void onCreate(Bundle b){super.onCreate(b);connection=Connection.saved(this);LinearLayout layout=new LinearLayout(this);layout.setOrientation(1);layout.setBackgroundColor(Color.rgb(14,17,22));if(Build.VERSION.SDK_INT>=30)layout.setOnApplyWindowInsetsListener((v,i)->{android.graphics.Insets in=i.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());v.setPadding(in.left,in.top,in.right,in.bottom);return i;});else layout.setOnApplyWindowInsetsListener((v,i)->{v.setPadding(i.getSystemWindowInsetLeft(),i.getSystemWindowInsetTop(),i.getSystemWindowInsetRight(),i.getSystemWindowInsetBottom());return i;});setContentView(layout);getWindow().setNavigationBarColor(Color.rgb(14,17,22));getWindow().setStatusBarColor(Color.rgb(14,17,22));web=new WebView(this);web.setBackgroundColor(Color.TRANSPARENT);layout.addView(web,new LinearLayout.LayoutParams(-1,-1));WebSettings settings=web.getSettings();settings.setJavaScriptEnabled(true);settings.setDomStorageEnabled(true);settings.setAllowFileAccess(false);settings.setAllowContentAccess(false);settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);web.addJavascriptInterface(new NativeBridge(),"TelaDropNative");web.setWebViewClient(new WebViewClient(){@Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r){return connection==null||!r.getUrl().toString().startsWith(connection.base+"/");}@Override public void onReceivedError(WebView v,WebResourceRequest r,WebResourceError e){if(r.isForMainFrame()){toast("PC indisponível. Confira o Wi-Fi ou leia o QR Code novamente.");welcome();}}});load();receive(getIntent());}
 private void returnToVideo(){
  if(CastControls.active!=null)CastControls.active.cancelPipGuard();
  if(returnPkg!=null){
   try{
    android.media.session.MediaSessionManager sessions=(android.media.session.MediaSessionManager)getSystemService(MEDIA_SESSION_SERVICE);
    for(android.media.session.MediaController controller:sessions.getActiveSessions(new ComponentName(this,MediaAccessService.class))){
     if(returnPkg.equals(controller.getPackageName())&&controller.getSessionActivity()!=null){
      controller.getSessionActivity().send();return;
     }
    }
   }catch(SecurityException|PendingIntent.CanceledException ignored){}
   Intent launch=getPackageManager().getLaunchIntentForPackage(returnPkg);
   if(launch!=null){launch.addFlags(Intent.FLAG_ACTIVITY_REORDER_TO_FRONT);startActivity(launch);return;}
  }
  moveTaskToBack(true);
 }
 public final class NativeBridge {
  @JavascriptInterface public void rememberTheme(String value){AppTheme.remember(MainActivity.this,value);}
  @JavascriptInterface public long versionCode(){try{android.content.pm.PackageInfo info=getPackageManager().getPackageInfo(getPackageName(),0);return Build.VERSION.SDK_INT>=28?info.getLongVersionCode():info.versionCode;}catch(Exception e){return 0;}}
  @JavascriptInterface public void openUrl(String url){
   // Only the paired PC's own download link; the browser downloads it and Android offers to install.
   if(connection==null||url==null||!url.startsWith(connection.base+"/download/android"))return;
   main.post(()->{try{startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse(url)));}catch(Exception e){toast("Não foi possível abrir o download.");}});
  }
  @JavascriptInterface public String savedTheme(){return getSharedPreferences("ui",0).getString("theme",AppTheme.BRAND);}
@JavascriptInterface public void returnToVideoApp(){main.post(MainActivity.this::returnToVideo);}@JavascriptInterface public void scanQr(){main.post(()->scan());}@JavascriptInterface public void floating(){main.post(MainActivity.this::floating);}@JavascriptInterface public void settings(){main.post(()->options());}@JavascriptInterface public void pipSettings(){main.post(MainActivity.this::pipSettings);}}
 private void toast(String text){main.post(()->{if(!isFinishing()&&!isDestroyed())Toast.makeText(this,text,Toast.LENGTH_LONG).show();});}
 private void welcome(){try{InputStream in=getAssets().open("onboarding.html");ByteArrayOutputStream out=new ByteArrayOutputStream();byte[] b=new byte[4096];int n;while((n=in.read(b))!=-1)out.write(b,0,n);in.close();web.loadDataWithBaseURL("https://teladrop.local/",out.toString("UTF-8"),"text/html","UTF-8",null);}catch(Exception ignored){}}
 private void load(){if(connection!=null)web.loadUrl(connection.controlUrl());else welcome();}
 private void connect(String raw){toast("Conectando ao PC…");network.execute(()->{try{Connection next=Connection.parse(raw);next.verify();next.register(this);next.save(this);main.post(()->{if(isDestroyed())return;connection=next;load();FloatingService.connectionChanged();sendPending();new AlertDialog.Builder(this).setTitle("Conectado").setMessage("Ative a bolha e a detecção de mídia. Depois, segure a bolha para escolher o destino.").setPositiveButton("Ativar bolha",(d,w)->floating()).setNegativeButton("Depois",null).show();});}catch(Exception e){toast("Não conectou. Use o mesmo Wi-Fi e o QR Code do TelaDrop aberto no PC.");}});}
 private void scan(){if(checkSelfPermission("android.permission.CAMERA")!=PackageManager.PERMISSION_GRANTED){requestPermissions(new String[]{"android.permission.CAMERA"},61);return;}startActivityForResult(new Intent(this,QrActivity.class),62);}
 private void floating(){if(!Settings.canDrawOverlays(this)){new AlertDialog.Builder(this).setTitle("Uma bolha, suas telas").setMessage("Permita que o TelaDrop apareça sobre outros apps. No Redmi, permita também janelas pop-up e retire a restrição de bateria. Depois volte e ative a bolha.").setPositiveButton("Permitir bolha",(d,w)->{resumeFloating=true;startActivity(new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION,Uri.parse("package:"+getPackageName())));}).setNegativeButton("Depois",null).show();return;}if(Build.VERSION.SDK_INT>=33&&checkSelfPermission("android.permission.POST_NOTIFICATIONS")!=PackageManager.PERMISSION_GRANTED){requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"},50);return;}startFloatingReady();}
 private void startFloatingReady(){try{startForegroundService(new Intent(this,FloatingService.class));sendPending();offerDetection();}catch(Exception e){toast("Confira a permissão de sobreposição do TelaDrop.");}}
 private void offerDetection(){boolean enabled=false;ComponentName component=new ComponentName(this,MediaAccessService.class);if(Build.VERSION.SDK_INT>=27)enabled=getSystemService(NotificationManager.class).isNotificationListenerAccessGranted(component);else{String list=Settings.Secure.getString(getContentResolver(),"enabled_notification_listeners");enabled=list!=null&&list.contains(component.flattenToString());}if(enabled||getSharedPreferences("ui",0).getBoolean("detection_prompted",false))return;getSharedPreferences("ui",0).edit().putBoolean("detection_prompted",true).apply();new AlertDialog.Builder(this).setTitle("Avisar quando houver vídeo").setMessage("Ative o acesso a sessões de mídia para a bolha reconhecer o que esta tocando. O TelaDrop não lê textos de mensagens. No YouTube, o PC também pode procurar pelo título e canal. Em outros apps de vídeo, arraste a bolha para usar o botão Transmitir.").setPositiveButton("Ativar deteccao",(d,w)->startActivity(new Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS))).setNegativeButton("Depois",null).show();}

 private void pipSettings(){
  Intent intent=new Intent("android.settings.PICTURE_IN_PICTURE_SETTINGS");
  if(MediaHandoff.supported(returnPkg))intent.setData(Uri.parse("package:"+returnPkg));
  try{startActivity(intent);}catch(android.content.ActivityNotFoundException unavailable){
   try{startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,Uri.parse("package:"+(returnPkg==null?getPackageName():returnPkg))));}catch(Exception ignored){}
  }
 }
 private void options(){new AlertDialog.Builder(this).setTitle("TelaDrop").setItems(new String[]{"Detectar vídeo em outros apps","Ler QR Code de outro PC","Reabrir ícone flutuante","Ocultar bolha","Transmitir pela bolha","Recarregar"},(d,index)->{if(index==0)new AlertDialog.Builder(this).setTitle("Reconhecer a mídia ativa").setMessage("O Android pede acesso a notificações para consultar as sessões de mídia. O TelaDrop usa apenas seus metadados e não lê mensagens. A identificação do vídeo é automática.").setPositiveButton("Ativar deteccao",(a,b)->startActivity(new Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS))).setNegativeButton("Depois",null).show();else if(index==1)scan();else if(index==2)floating();else if(index==3)stopService(new Intent(this,FloatingService.class));else if(index==4)new AlertDialog.Builder(this).setTitle("Transmitir pela bolha").setMessage("Para apps que têm botão Transmitir, o TelaDrop usa a acessibilidade do Android: só quando você soltar a bolha numa região, ele toca em Transmitir no app que está na tela e escolhe o TelaDrop na lista. Ele não lê nem guarda o conteúdo das telas e não age em nenhum outro momento. Na próxima tela, ative \"TelaDrop — transmitir pela bolha\".").setPositiveButton("Abrir acessibilidade",(a,b)->startActivity(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))).setNegativeButton("Cancelar",null).show();else load();}).show();}
 private void receive(Intent i){String pkg=i.getStringExtra("return_pkg");
 if(MediaLink.twitch(pkg)||MediaLink.castApp(pkg)||MediaLink.youtube(pkg))returnPkg=pkg;
 if(i.getBooleanExtra("transferred",false)){pendingUri=null;i.removeExtra("transferred");web.evaluateJavascript("if(typeof refresh===\"function\")refresh()",null);}
 String uri=i.getStringExtra("pending_uri");if(uri!=null){externalVideo=i.getBooleanExtra("external_video",false);pendingUri=uri;i.removeExtra("pending_uri");sendPending();}}
 private void sendPending(){if(pendingUri==null||connection==null||!Settings.canDrawOverlays(this))return;try{startForegroundService(new Intent(this,FloatingService.class).setAction("PREPARE_SHARED").putExtra("uri",pendingUri).putExtra("external_video",externalVideo));pendingUri=null;if(returnPkg!=null)main.post(this::returnToVideo);}catch(Exception e){toast("Ative a bolha para preparar o vídeo.");}}
 @Override protected void onNewIntent(Intent i){super.onNewIntent(i);setIntent(i);receive(i);}
 @Override protected void onResume(){super.onResume();main.post(pulse);if(resumeFloating&&Settings.canDrawOverlays(this)){resumeFloating=false;main.post(()->floating());}}
 @Override protected void onPause(){main.removeCallbacks(pulse);super.onPause();}
 @Override public void onRequestPermissionsResult(int req,String[] permissions,int[] results){super.onRequestPermissionsResult(req,permissions,results);if(req==50){startFloatingReady();return;}if(req==61){if(results.length>0&&results[0]==PackageManager.PERMISSION_GRANTED)scan();else toast("A conexão usa a câmera. Permita o acesso para ler o QR Code.");}}
 @Override protected void onActivityResult(int req,int result,Intent data){super.onActivityResult(req,result,data);if(req==62&&result==RESULT_OK&&data!=null)connect(data.getStringExtra("connection"));}
 @Override public void onBackPressed(){if(returnPkg!=null)returnToVideo();else if(web.canGoBack())web.goBack();else super.onBackPressed();}
 @Override protected void onDestroy(){main.removeCallbacksAndMessages(null);network.shutdown();web.removeJavascriptInterface("TelaDropNative");web.destroy();super.onDestroy();}
}
