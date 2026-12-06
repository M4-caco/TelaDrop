package app.flowlink.companion;
import android.content.*;
import android.net.Uri;
import org.json.JSONObject;
import java.net.*;
import java.io.*;

final class Connection {
 final String base, token;
 Connection(String b,String t){base=b;token=t;}
 static boolean isPairingShape(String text){return PairingUrl.valid(text);}
 static Connection parse(String text) throws Exception {
  if(!isPairingShape(text))throw new Exception("QR Code do MultiClean invalido.");
  Uri u=Uri.parse(text.trim());String host=u.getHost();String token=u.getQueryParameter("token");
  if(!"http".equals(u.getScheme()) || host==null || u.getUserInfo()!=null || token==null || !token.matches("[A-Za-z0-9_-]{20,128}"))throw new Exception("Leia o QR Code do MultiClean no PC.");
  if(u.getPort()<1 || u.getPort()>65535)throw new Exception("Endereco do PC sem porta valida.");
  InetAddress a=InetAddress.getByName(host);
  if(!(a.isSiteLocalAddress()||a.isLinkLocalAddress()||a.isLoopbackAddress()))throw new Exception("Use o endereco do PC na sua rede local.");
  String base="http://"+(host.contains(":")?"["+host+"]":host)+":"+u.getPort();return new Connection(base,token);
 }
 static Connection saved(Context c){android.content.SharedPreferences p=c.getSharedPreferences("connection",0);String b=p.getString("base",null),t=p.getString("token",null);return b==null||t==null?null:new Connection(b,t);}
 void save(Context c){c.getSharedPreferences("connection",0).edit().putString("base",base).putString("token",token).apply();}
 void register(Context context)throws Exception{android.content.SharedPreferences p=context.getSharedPreferences("connection",0);String id=p.getString("device_id",null);if(id==null){id=java.util.UUID.randomUUID().toString().replace("-","");p.edit().putString("device_id",id).apply();}pair(new JSONObject().put("device_id",id).put("name",android.os.Build.MODEL));}
 String controlUrl(){return base+"/control-ui?token="+Uri.encode(token);}
 HttpURLConnection open(String path,String method)throws Exception {
  HttpURLConnection c=(HttpURLConnection)new URL(base+path).openConnection();c.setConnectTimeout(10000);c.setReadTimeout(15000);c.setInstanceFollowRedirects(false);c.setRequestMethod(method);c.setRequestProperty("X-FlowLink-Token",token);return c;
 }
 JSONObject result(HttpURLConnection c)throws Exception {
  int code=c.getResponseCode();InputStream in=code<400?c.getInputStream():c.getErrorStream();ByteArrayOutputStream out=new ByteArrayOutputStream();if(in!=null){byte[] b=new byte[4096];int n;while((n=in.read(b))!=-1){if(out.size()+n>1024*1024)throw new Exception("Resposta do PC muito grande.");out.write(b,0,n);}in.close();}
  JSONObject d=new JSONObject(out.toString("UTF-8"));if(code<200||code>=300)throw new Exception(d.optString("error","Conexao recusada pelo PC."));return d;
 }
 JSONObject state()throws Exception{HttpURLConnection c=open("/api/state","GET");try{return result(c);}finally{c.disconnect();}}
 JSONObject job(String id)throws Exception{HttpURLConnection c=open("/api/job?id="+Uri.encode(id),"GET");try{return result(c);}finally{c.disconnect();}}
 void verify()throws Exception{HttpURLConnection c=open("/api/state","GET");try{result(c);}finally{c.disconnect();}}
 JSONObject command(JSONObject d)throws Exception{return post("/api/command",d);}
 JSONObject pair(JSONObject d)throws Exception{return post("/api/pair",d);}
 JSONObject post(String path,JSONObject d)throws Exception{HttpURLConnection c=open(path,"POST");try{byte[] bytes=d.toString().getBytes("UTF-8");c.setDoOutput(true);c.setRequestProperty("Content-Type","application/json");c.setFixedLengthStreamingMode(bytes.length);try(OutputStream o=c.getOutputStream()){o.write(bytes);}return result(c);}finally{c.disconnect();}}
}
