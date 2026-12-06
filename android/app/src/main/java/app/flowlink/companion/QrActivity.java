package app.flowlink.companion;
import android.app.*;
import android.os.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.*;
import android.hardware.camera2.*;
import android.media.Image;
import android.media.ImageReader;
import android.view.*;
import android.widget.*;
import com.google.zxing.*;
import com.google.zxing.common.HybridBinarizer;
import java.nio.ByteBuffer;
import java.util.*;

public class QrActivity extends Activity {
 private int sensorOrientation=90;private TextureView preview;private CameraDevice camera;private CameraCaptureSession session;private ImageReader reader;private HandlerThread worker;private Handler handler;private boolean found=false,opening=false;private final MultiFormatReader decoder=new MultiFormatReader();
 @Override public void onCreate(Bundle b){super.onCreate(b);if(checkSelfPermission("android.permission.CAMERA")!=PackageManager.PERMISSION_GRANTED){setResult(RESULT_CANCELED);finish();return;}getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN|View.SYSTEM_UI_FLAG_HIDE_NAVIGATION|View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
 FrameLayout frame=new FrameLayout(this);frame.setBackgroundColor(Color.BLACK);
 preview=new TextureView(this);frame.addView(preview,new FrameLayout.LayoutParams(-1,-1,Gravity.CENTER));
 frame.addOnLayoutChangeListener((v,l,t,r,bt,ol,ot,or,ob)->fitPreview());
 frame.addView(new View(this){
  final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
  protected void onDraw(Canvas c){
   float w=getWidth(),h=getHeight(),d=getResources().getDisplayMetrics().density;
   float side=Math.min(Math.min(w,h)*.68f,320*d),left=(w-side)/2,top=(h-side)/2;
   RectF box=new RectF(left,top,left+side,top+side);
   Path shade=new Path();shade.setFillType(Path.FillType.EVEN_ODD);
   shade.addRect(0,0,w,h,Path.Direction.CW);shade.addRoundRect(box,14*d,14*d,Path.Direction.CW);
   paint.setStyle(Paint.Style.FILL);paint.setColor(0xaf070911);c.drawPath(shade,paint);
   paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(2*d);paint.setColor(0xffcbe6ed);
   c.drawRoundRect(box,14*d,14*d,paint);
   paint.setStyle(Paint.Style.FILL);paint.setColor(Color.WHITE);paint.setTextAlign(Paint.Align.CENTER);
   paint.setTextSize(18*d);c.drawText("Enquadre o QR Code do PC",w/2,top-24*d,paint);
  }
 });
 Button back=new Button(this);back.setText("Voltar");back.setAllCaps(false);back.setTextColor(Color.WHITE);back.setBackgroundTintList(android.content.res.ColorStateList.valueOf(0xff312c3c));back.setOnClickListener(v->finish());
 FrameLayout.LayoutParams button=new FrameLayout.LayoutParams(-2,-2,Gravity.BOTTOM|Gravity.CENTER_HORIZONTAL);button.bottomMargin=Math.round(32*getResources().getDisplayMetrics().density);frame.addView(back,button);
 setContentView(frame);Map<DecodeHintType,Object> hints=new EnumMap<>(DecodeHintType.class);hints.put(DecodeHintType.POSSIBLE_FORMATS,Collections.singletonList(BarcodeFormat.QR_CODE));hints.put(DecodeHintType.TRY_HARDER,Boolean.TRUE);decoder.setHints(hints);preview.setSurfaceTextureListener(new TextureView.SurfaceTextureListener(){public void onSurfaceTextureAvailable(SurfaceTexture t,int w,int h){open();}public void onSurfaceTextureSizeChanged(SurfaceTexture t,int w,int h){}public boolean onSurfaceTextureDestroyed(SurfaceTexture t){close();return true;}public void onSurfaceTextureUpdated(SurfaceTexture t){}});}
 @Override protected void onResume(){super.onResume();worker=new HandlerThread("MultiClean-QR");worker.start();handler=new Handler(worker.getLooper());if(preview.isAvailable())open();}
 private void fitPreview(){
  View frame=(View)preview.getParent();
  int w=frame.getWidth(),h=frame.getHeight();
  if(w<=0||h<=0)return;
  int display=getWindowManager().getDefaultDisplay().getRotation()*90;
  boolean swapped=(sensorOrientation-display+360)%180!=0;
  float ratio=swapped?480f/640:640f/480;
  int width=Math.max(w,Math.round(h*ratio)),height=Math.round(width/ratio);
  FrameLayout.LayoutParams lp=(FrameLayout.LayoutParams)preview.getLayoutParams();
  if(lp.width!=width||lp.height!=height){lp.width=width;lp.height=height;preview.setLayoutParams(lp);}
 }
 private void open(){if(opening||camera!=null||handler==null||!preview.isAvailable())return;opening=true;try{CameraManager manager=(CameraManager)getSystemService(CAMERA_SERVICE);String chosen=null;for(String id:manager.getCameraIdList()){Integer facing=manager.getCameraCharacteristics(id).get(CameraCharacteristics.LENS_FACING);if(facing!=null&&facing==CameraCharacteristics.LENS_FACING_BACK){chosen=id;break;}}if(chosen==null)throw new Exception();Integer angle=manager.getCameraCharacteristics(chosen).get(CameraCharacteristics.SENSOR_ORIENTATION);if(angle!=null)sensorOrientation=angle;fitPreview();reader=ImageReader.newInstance(640,480,android.graphics.ImageFormat.YUV_420_888,2);reader.setOnImageAvailableListener(this::decode,handler);manager.openCamera(chosen,new CameraDevice.StateCallback(){public void onOpened(CameraDevice d){opening=false;if(isFinishing()||handler==null){d.close();return;}camera=d;try{SurfaceTexture texture=preview.getSurfaceTexture();texture.setDefaultBufferSize(640,480);Surface surface=new Surface(texture);CaptureRequest.Builder request=d.createCaptureRequest(CameraDevice.TEMPLATE_PREVIEW);request.addTarget(surface);request.addTarget(reader.getSurface());request.set(CaptureRequest.CONTROL_AF_MODE,CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_PICTURE);d.createCaptureSession(Arrays.asList(surface,reader.getSurface()),new CameraCaptureSession.StateCallback(){public void onConfigured(CameraCaptureSession s){session=s;try{s.setRepeatingRequest(request.build(),null,handler);}catch(Exception e){fail();}}public void onConfigureFailed(CameraCaptureSession s){fail();}},handler);}catch(Exception e){fail();}}public void onDisconnected(CameraDevice d){d.close();camera=null;opening=false;}public void onError(CameraDevice d,int error){d.close();camera=null;opening=false;fail();}},handler);}catch(Exception e){opening=false;fail();}}
 private void decode(ImageReader input){Image image=null;try{image=input.acquireLatestImage();if(image==null||found)return;Image.Plane plane=image.getPlanes()[0];ByteBuffer buffer=plane.getBuffer();int w=image.getWidth(),h=image.getHeight(),row=plane.getRowStride(),pixel=plane.getPixelStride();byte[] luminance=new byte[w*h];for(int y=0;y<h;y++)for(int x=0;x<w;x++)luminance[y*w+x]=buffer.get(y*row+x*pixel);PlanarYUVLuminanceSource source=new PlanarYUVLuminanceSource(luminance,w,h,0,0,w,h,false);Result result=decoder.decodeWithState(new BinaryBitmap(new HybridBinarizer(source)));String text=result.getText();if(!Connection.isPairingShape(text))return;found=true;runOnUiThread(()->{setResult(RESULT_OK,new Intent().putExtra("connection",text));finish();});}catch(NotFoundException ignored){}catch(Exception ignored){}finally{decoder.reset();if(image!=null)image.close();}}
 private void fail(){runOnUiThread(()->{Toast.makeText(this,"Camera indisponivel. Confira a permissao da camera e tente novamente.",Toast.LENGTH_LONG).show();finish();});}
 private void close(){if(session!=null){session.close();session=null;}if(camera!=null){camera.close();camera=null;}if(reader!=null){reader.close();reader=null;}opening=false;}
 @Override protected void onPause(){close();if(worker!=null){worker.quitSafely();worker=null;}handler=null;super.onPause();}
}
