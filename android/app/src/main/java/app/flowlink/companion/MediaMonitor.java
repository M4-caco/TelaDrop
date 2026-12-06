package app.flowlink.companion;
import android.content.*;
import android.media.*;
import android.media.session.*;
import android.os.*;
import java.util.*;

final class MediaMonitor {
 interface Sink {void detected(String link,String title,String app);void unavailable(String reason);boolean keepPaused(String link,String app);}
 private final Context context;private final Sink sink;private final Handler handler=new Handler(Looper.getMainLooper());private final MediaSessionManager manager;private final Map<MediaController,MediaController.Callback> controllers=new LinkedHashMap<>();private boolean listening=false;
 private final Map<String,TrackSource> sources=new HashMap<>();
 private ComponentName component;
 private final Runnable poll=new Runnable(){
  public void run(){
   if(!listening)return;
   try{choose(manager.getActiveSessions(component));}
   catch(SecurityException denied){stop();sink.unavailable("Ative a detecção de mídia no MultiClean.");return;}
   handler.postDelayed(this,1500);
  }
 };
 private final MediaSessionManager.OnActiveSessionsChangedListener changed=this::setControllers;
 MediaMonitor(Context c,Sink s){context=c;sink=s;manager=(MediaSessionManager)c.getSystemService(Context.MEDIA_SESSION_SERVICE);}
 void start(){stop();try{component=new ComponentName(context,MediaAccessService.class);manager.addOnActiveSessionsChangedListener(changed,component,handler);listening=true;setControllers(manager.getActiveSessions(component));handler.postDelayed(poll,1500);}catch(SecurityException e){sink.unavailable("Ative Detectar midia nas opcoes do MultiClean.");}}
 void stop(){handler.removeCallbacks(poll);if(listening){try{manager.removeOnActiveSessionsChangedListener(changed);}catch(Exception ignored){}listening=false;}for(Map.Entry<MediaController,MediaController.Callback> e:controllers.entrySet())e.getKey().unregisterCallback(e.getValue());controllers.clear();}
 private void setControllers(List<MediaController> list){for(Map.Entry<MediaController,MediaController.Callback> e:controllers.entrySet())e.getKey().unregisterCallback(e.getValue());controllers.clear();if(list!=null)for(MediaController c:list){MediaController.Callback cb=new MediaController.Callback(){@Override public void onMetadataChanged(MediaMetadata m){choose();}@Override public void onPlaybackStateChanged(PlaybackState s){choose();}@Override public void onSessionDestroyed(){choose();}};controllers.put(c,cb);c.registerCallback(cb,handler);}choose();}
 void lookupFailed(String source){for(TrackSource tracker:sources.values())tracker.lookupFailed(source);}
 void refresh(){choose();}
 private void choose(){choose(new ArrayList<>(controllers.keySet()));}
 private void choose(List<MediaController> sessions){List<MediaController> ordered=new ArrayList<>(sessions);for(MediaSession.Token token:MediaAccessService.mediaTokens()){
   boolean known=false;
   for(MediaController registered:ordered)if(registered.getSessionToken().equals(token)){known=true;break;}
   if(!known){
    MediaController extra=new MediaController(context,token);
    if(MediaLink.twitch(extra.getPackageName())||MediaLink.youcine(extra.getPackageName()))ordered.add(extra);
   }
  }
  String youcineReason=null;boolean inactiveYoucine=false;
  ordered.sort((a,b)->Integer.compare(playing(b),playing(a)));for(MediaController c:ordered){int playback=playing(c);if(MediaLink.youcine(c.getPackageName())&&playback!=2){
   PlaybackState state=c.getPlaybackState();
   if(state==null||state.getState()==PlaybackState.STATE_NONE){
    MediaMetadata data=c.getMetadata();MediaDescription desc=data==null?null:data.getDescription();
    String address=additionalSource(c,desc,data);
    if(address!=null){sink.detected(address,desc!=null&&desc.getTitle()!=null?desc.getTitle().toString():"YouCine",c.getPackageName());return;}
    youcineReason="YouCine visível ao Android, sem estado de reprodução ou endereço de vídeo.";
   }else{inactiveYoucine=true;youcineReason="A sessão do YouCine não indica reprodução ativa.";}
  }
  if(playback==0)continue;MediaMetadata m=c.getMetadata();if(m==null){
   if(playback==2&&(MediaLink.twitch(c.getPackageName())||MediaLink.youcine(c.getPackageName()))){
    if(MediaLink.youcine(c.getPackageName()))youcineReason="O YouCine está reproduzindo, mas a sessão não publicou o endereço do vídeo.";
    String source=additionalSource(c,null,null);
    if(source!=null){sink.detected(source,"Vídeo",c.getPackageName());return;}
   }
   continue;
  }String uri=m.getString(MediaMetadata.METADATA_KEY_MEDIA_URI),id=m.getString(MediaMetadata.METADATA_KEY_MEDIA_ID);MediaDescription d=m.getDescription();if(uri==null&&d.getMediaUri()!=null)uri=d.getMediaUri().toString();if(id==null)id=d.getMediaId();String title=m.getString(MediaMetadata.METADATA_KEY_TITLE);if(title==null&&d.getTitle()!=null)title=d.getTitle().toString();String link=MediaLink.find(c.getPackageName(),uri,id);if(MediaLink.youtube(c.getPackageName())&&title!=null){
    String metadata=null;
    String channel=m.getString(MediaMetadata.METADATA_KEY_ARTIST);
    if(channel==null && d.getSubtitle()!=null)channel=d.getSubtitle().toString();
    if(channel!=null&&!channel.trim().isEmpty()&&!title.trim().isEmpty()){
     try{metadata="metadata:"+new org.json.JSONObject().put("title",title).put("channel",channel)
      .put("duration",Math.max(0,m.getLong(MediaMetadata.METADATA_KEY_DURATION)/1000)).toString();}catch(org.json.JSONException ignored){}
    }
    link=sources.computeIfAbsent(c.getPackageName(),pkg->new TrackSource()).resolve(link,title+"\n"+(channel==null?"":channel),metadata);
   }
   boolean isTwitch=MediaLink.twitch(c.getPackageName()),isYoucine=MediaLink.youcine(c.getPackageName());
   if(link==null&&(isTwitch||isYoucine))link=additionalSource(c,d,m);
   if(playback==1){if(sink.keepPaused(link,c.getPackageName()))return;continue;}if(link==null&&isYoucine){youcineReason="YouCine detectado. A sessão não publicou o endereço do vídeo.";continue;}if(link==null){sink.unavailable(isTwitch?"Aguardando o canal ou endereço da Twitch.":isYoucine?"O YouCine não publicou o endereço deste vídeo. Use Transmitir → MultiClean.":"Aguardando o endereço do vídeo ou o título e canal do YouTube.");return;}sink.detected(link,title==null?"Video detectado":title,c.getPackageName());return;}String[] notice=MediaAccessService.youcineNotification();
  if(!inactiveYoucine&&notice[1]!=null){sink.detected(notice[1],"YouCine",notice[0]);return;}
  if(youcineReason!=null){sink.unavailable(youcineReason);return;}
  if(notice[0]!=null){sink.unavailable("Notificação de mídia do YouCine encontrada sem endereço reproduzível.");return;}
  sink.unavailable(ordered.isEmpty()?"Nenhuma sessão de mídia visível ao MultiClean.":"Nenhuma sessão ativa com vídeo identificável.");
 }
 private static String playbackAddress(MediaDescription item,Bundle extra,boolean twitch){
  if(item!=null){
   String uri=item.getMediaUri()==null?null:item.getMediaUri().toString();
   for(String value:new String[]{uri,item.getMediaId()}){
    String link=twitch?MediaLink.twitchAddress(value):MediaLink.http(value);
    if(link!=null)return link;
   }
  }
  if(extra!=null){
   for(String key:new String[]{"android.media.metadata.MEDIA_URI","stream_url","playback_url","video_url","media_uri"}){
    Object value=extra.get(key);if(value==null)continue;
    String link=twitch?MediaLink.twitchAddress(value.toString()):MediaLink.http(value.toString());
    if(link!=null)return link;
   }
  }
  return null;
 }
 private static String additionalSource(MediaController c,MediaDescription desc,MediaMetadata metadata){
  boolean twitch=MediaLink.twitch(c.getPackageName());
  String link=playbackAddress(desc,desc==null?null:desc.getExtras(),twitch);
  if(link!=null)return link;
  PlaybackState playback=c.getPlaybackState();
  if(playback!=null){
   long activeId=playback.getActiveQueueItemId();
   List<MediaSession.QueueItem> queue=activeId!=MediaSession.QueueItem.UNKNOWN_ID?c.getQueue():null;
   if(activeId!=MediaSession.QueueItem.UNKNOWN_ID&&queue!=null)for(MediaSession.QueueItem item:queue){
    if(item.getQueueId()!=activeId)continue;
    MediaDescription active=item.getDescription();link=playbackAddress(active,active.getExtras(),twitch);
    if(link!=null)return link;
   }
   link=playbackAddress(null,playback.getExtras(),twitch);if(link!=null)return link;
  }
  if(MediaLink.youcine(c.getPackageName())){
   link=MediaAccessService.stream(c.getExtras());if(link!=null)return link;
   if(desc!=null){link=MediaAccessService.stream(desc.getExtras());if(link!=null)return link;}
   if(playback!=null){link=MediaAccessService.stream(playback.getExtras());if(link!=null)return link;}
  }
  if(metadata!=null){
   for(String key:MediaLink.STREAM_KEYS){
    link=MediaLink.http(metadata.getString(key));if(link!=null)return link;
   }
   if(twitch){
    String artist=metadata.getString(MediaMetadata.METADATA_KEY_ARTIST);
    if(artist==null&&desc.getSubtitle()!=null)artist=desc.getSubtitle().toString();
    return MediaLink.twitchLive(artist,metadata.getLong(MediaMetadata.METADATA_KEY_DURATION));
   }
  }
  return null;
 }
 private static int playing(MediaController c){PlaybackState s=c.getPlaybackState();if(s==null)return 0;return (s.getState()==PlaybackState.STATE_PLAYING||s.getState()==PlaybackState.STATE_BUFFERING||s.getState()==PlaybackState.STATE_CONNECTING)?2:s.getState()==PlaybackState.STATE_PAUSED?1:0;}
}
