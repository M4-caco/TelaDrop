package app.flowlink.companion;
import java.net.URI;
import java.net.URLDecoder;
final class PairingUrl {
 static boolean valid(String text){try{if(text==null||text.length()>4096)return false;URI u=new URI(text.trim());if(!"http".equals(u.getScheme())||u.getHost()==null||u.getRawUserInfo()!=null||!"/control-ui".equals(u.getPath())||u.getPort()<1||u.getPort()>65535)return false;String query=u.getRawQuery();if(query==null)return false;String token=null;for(String part:query.split("&")){String[] entry=part.split("=",2);if("token".equals(URLDecoder.decode(entry[0],"UTF-8"))){if(token!=null)return false;token=entry.length>1?URLDecoder.decode(entry[1],"UTF-8"):"";}}return token!=null&&token.matches("[A-Za-z0-9_-]{20,128}");}catch(Exception e){return false;}}
}
