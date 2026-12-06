package app.teladrop;

import android.app.Notification;
import android.media.session.MediaSession;
import android.service.notification.NotificationListenerService;
import android.service.notification.StatusBarNotification;
import java.util.LinkedHashMap;
import java.util.Map;

/** Keep current media tokens and playback addresses published by video apps in memory. */
public class MediaAccessService extends NotificationListenerService {
 private static final Map<String,MediaSession.Token> tokens=new LinkedHashMap<>();
 private static final Map<String,String[]> castNotices=new LinkedHashMap<>();
 static synchronized String[] castNotification(){
  if(castNotices.size()!=1)return new String[]{null,null};
  return castNotices.values().iterator().next().clone();
 }
 static String stream(android.os.Bundle extras){
  if(extras==null)return null;
  Object[] values=new Object[MediaLink.STREAM_KEYS.length];
  for(int i=0;i<values.length;i++)values[i]=extras.get(MediaLink.STREAM_KEYS[i]);
  return MediaLink.onlyStream(values);
 }
 static synchronized MediaSession.Token[] mediaTokens(){
  return tokens.values().toArray(new MediaSession.Token[0]);
 }
 private static boolean supported(StatusBarNotification entry){
  return MediaLink.twitch(entry.getPackageName())||MediaLink.castApp(entry.getPackageName());
 }
 private static synchronized void update(StatusBarNotification entry){
  if(!supported(entry))return;
  Notification notification=entry.getNotification();
  Object token=notification.extras==null?null:notification.extras.get(Notification.EXTRA_MEDIA_SESSION);
  castNotices.remove(entry.getKey());
  if(MediaLink.castApp(entry.getPackageName())&&Notification.CATEGORY_TRANSPORT.equals(notification.category)&&entry.isOngoing())
   castNotices.put(entry.getKey(),new String[]{entry.getPackageName(),stream(notification.extras)});
  if(token instanceof MediaSession.Token)tokens.put(entry.getKey(),(MediaSession.Token)token);
  else tokens.remove(entry.getKey());
 }
 @Override public void onListenerConnected(){
  synchronized(MediaAccessService.class){tokens.clear();castNotices.clear();}
  StatusBarNotification[] current=getActiveNotifications();
  if(current!=null)for(StatusBarNotification entry:current)update(entry);
  FloatingService.mediaAccessChanged();
 }
 @Override public void onNotificationPosted(StatusBarNotification entry){update(entry);}
 @Override public void onNotificationRemoved(StatusBarNotification entry){
  if(supported(entry))synchronized(MediaAccessService.class){tokens.remove(entry.getKey());castNotices.remove(entry.getKey());}
 }
 @Override public void onListenerDisconnected(){
  synchronized(MediaAccessService.class){tokens.clear();castNotices.clear();}
  FloatingService.mediaAccessChanged();
 }
}
