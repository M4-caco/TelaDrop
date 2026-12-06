package app.teladrop;
import java.net.URI;
/** Only explicit media URIs/IDs; titles and artwork are never used as video IDs. */
final class MediaLink {
 static String http(String value){try{if(value==null||value.length()>8192)return null;URI u=new URI(value);String s=u.getScheme();if(!("http".equals(s)||"https".equals(s))||u.getHost()==null||u.getRawUserInfo()!=null)return null;return value;}catch(Exception e){return null;}}
 static boolean youtube(String pkg){return "com.google.android.youtube".equals(pkg)||"com.google.android.youtube.tv".equals(pkg)||"com.google.android.apps.youtube.music".equals(pkg);}
 static String youtubeId(String value){try{String link=http(value);if(link==null)return null;URI u=new URI(link);String host=u.getHost().toLowerCase(java.util.Locale.ROOT),path=u.getPath();String id=null;if(host.equals("youtu.be")||host.equals("www.youtu.be")){id=path.replaceFirst("^/","");}else if(host.equals("youtube.com")||host.equals("www.youtube.com")||host.equals("m.youtube.com")||host.equals("music.youtube.com")||host.equals("www.youtube-nocookie.com")||host.equals("youtube-nocookie.com")){if(path.equals("/watch")&&u.getRawQuery()!=null){for(String q:u.getRawQuery().split("&"))if(q.startsWith("v=")){if(id!=null)return null;id=q.substring(2);}}else if(path.matches("/(shorts|live|embed|v)/[A-Za-z0-9_-]{11}"))id=path.substring(path.lastIndexOf('/')+1);}return id!=null&&id.matches("[A-Za-z0-9_-]{11}")?id:null;}catch(Exception e){return null;}}
 static final String[] STREAM_KEYS={"android.media.metadata.MEDIA_URI","stream_url","playback_url","video_url","media_uri","streamUrl","playbackUrl","videoUrl","mediaUri"};
 static String onlyStream(Object[] values){
  String result=null;
  for(Object value:values){
   if(value==null)continue;
   String url=http(value.toString());
   if(url==null)continue;
   if(result!=null&&!result.equals(url))return null;
   result=url;
  }
  return result;
 }
 static boolean twitch(String pkg){return "tv.twitch.android.app".equals(pkg);}
 /** Video apps without a dedicated adapter: the bubble reads their published address or uses their Transmitir button. */
 static boolean castApp(String pkg){
  if(pkg==null||youtube(pkg)||twitch(pkg))return false;
  return !(pkg.equals("app.teladrop")||pkg.equals("android")||pkg.startsWith("com.android.")||pkg.contains("launcher")||pkg.equals("com.google.android.apps.nexuslauncher")||pkg.startsWith("com.miui.home")||pkg.startsWith("com.sec.android.app.launcher"));
 }
 static String twitchAddress(String raw){
  if(raw==null)return null;
  try{
   URI value=URI.create(raw);String path=value.getPath();
   if("twitch".equalsIgnoreCase(value.getScheme())){
    if("stream".equals(value.getHost())&&path.matches("/[A-Za-z0-9_]{1,25}"))return "https://www.twitch.tv"+path;
    if("video".equals(value.getHost())&&path.matches("/[0-9]+"))return "https://www.twitch.tv/videos"+path;
   }
   if(http(raw)!=null)return raw;
  }catch(IllegalArgumentException ignored){}
  return null;
 }
 static String twitchLive(String artist,long duration){
  if(duration>0||artist==null)return null;
  String channel=artist.trim().replaceFirst("^@","");
  return channel.matches("[A-Za-z0-9_]{1,25}")?"https://www.twitch.tv/"+channel:null;
 }
 static String find(String pkg,String mediaUri,String mediaId){if(youtube(pkg)){String id=mediaId!=null&&mediaId.matches("[A-Za-z0-9_-]{11}")?mediaId:youtubeId(mediaId);String fromUri=youtubeId(mediaUri);if(id!=null&&fromUri!=null&&!id.equals(fromUri))return null;String exact=id!=null?id:fromUri;if(exact!=null)return "https://www.youtube.com/watch?v="+exact;
  // YouTube can publish a direct playback URL instead of a watch-page URL.
  for(String candidate:new String[]{mediaUri,mediaId}){
   if(http(candidate)==null)continue;
   URI u=URI.create(candidate);
   if("https".equals(u.getScheme())&&u.getHost().toLowerCase(java.util.Locale.ROOT).endsWith(".googlevideo.com")&&"/videoplayback".equals(u.getPath()))return candidate;
  }
  return null;}String link=http(mediaUri);return link!=null?link:http(mediaId);}
}
