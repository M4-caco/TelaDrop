package app.flowlink.companion;

import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.media.session.MediaController;
import android.media.session.MediaSessionManager;
import android.media.session.PlaybackState;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import java.util.ArrayList;
import java.util.List;

/** Called only after a user-initiated drop has successfully opened on the PC. */
final class MediaHandoff {
 static boolean supported(String pkg){return MediaLink.youtube(pkg)||MediaLink.twitch(pkg)||MediaLink.youcine(pkg);}
 static void open(Context context,String pkg,boolean pausePhone){
  final List<MediaController> local=new ArrayList<>();
  if(pausePhone&&supported(pkg))try{
   MediaSessionManager sessions=(MediaSessionManager)context.getSystemService(Context.MEDIA_SESSION_SERVICE);
   for(MediaController c:sessions.getActiveSessions(new ComponentName(context,MediaAccessService.class))){
    MediaController.PlaybackInfo info=c.getPlaybackInfo();
    // Unknown output is left alone too: it may be controlling the PC over DLNA.
    if(info!=null&&HandoffPolicy.canPause(pkg,c.getPackageName(),info.getPlaybackType()==MediaController.PlaybackInfo.PLAYBACK_TYPE_REMOTE)){
     PlaybackState state=c.getPlaybackState();
     if(state!=null&&(state.getState()==PlaybackState.STATE_PLAYING||state.getState()==PlaybackState.STATE_BUFFERING)){
      c.getTransportControls().pause();local.add(c);
     }
    }
   }
  }catch(RuntimeException ignored){}
  final Handler main=new Handler(Looper.getMainLooper());
  final long until=SystemClock.uptimeMillis()+650;
  main.post(new Runnable(){public void run(){
   boolean playing=false;
   for(MediaController c:local){PlaybackState state=c.getPlaybackState();playing|=state!=null&&state.getState()==PlaybackState.STATE_PLAYING;}
   if(playing&&SystemClock.uptimeMillis()<until){main.postDelayed(this,75);return;}
   YouCineControls controls=YouCineControls.active;
   if(controls!=null&&supported(pkg))controls.guardPictureInPicture(pkg);
   Intent intent=new Intent(context,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP)
     .putExtra("return_pkg",pkg).putExtra("transferred",true);
   try{context.startActivity(intent);}catch(RuntimeException ignored){
    android.widget.Toast.makeText(context,"Vídeo aberto no PC. Toque duas vezes na bolha para abrir o MultiClean.",android.widget.Toast.LENGTH_LONG).show();
   }
  }});
 }
}
