package app.flowlink.companion;
import com.google.zxing.*;
import com.google.zxing.common.HybridBinarizer;
import java.awt.image.BufferedImage;
import javax.imageio.ImageIO;
import java.io.File;
public final class NativeLogicTest {
 static int count=0;
 static void check(boolean ok,String message){count++;if(!ok)throw new AssertionError(message);}
 public static void main(String[] args)throws Exception{
  check("https://www.youtube.com/watch?v=M7lc1UVf-VE".equals(MediaLink.find("com.google.android.youtube",null,"M7lc1UVf-VE")),"YouTube explicit media ID");
  check(MediaLink.find("other.app",null,"M7lc1UVf-VE")==null,"Opaque IDs in other apps are not guessed");
  check(MediaLink.find("com.google.android.youtube",null,"title of video")==null,"Titles are not guessed");
  check(MediaLink.find("com.google.android.youtube",null,null)==null,"Missing link is unavailable");
  check("https://kick.com/channel".equals(MediaLink.find("other.app","https://kick.com/channel",null)),"Explicit platform URL");
  check(MediaLink.find("other.app","content://private/file",null)==null,"Private content URI is not sent");
  check(MediaLink.find("other.app","file:///private/file",null)==null,"File URI is rejected");
  check(MediaLink.find("other.app","https://user:pass@example.org/a",null)==null,"Credentials in URLs are rejected");
  check(MediaLink.find("other.app","https://example.org/a b",null)==null,"Spaces are rejected");
  check(MediaLink.find("com.google.android.youtube","https://www.youtube.com/watch?v=M7lc1UVf-VE","abcdefghijk")==null,"Conflicting old URI is rejected");
  check("https://www.youtube.com/watch?v=abcdefghijk".equals(MediaLink.find("com.google.android.youtube",null,"abcdefghijk")),"New explicit ID is preserved");
  check(MediaLink.find("com.google.android.youtube","https://example.org/video",null)==null,"YouTube requires an exact video link");
  check("https://www.youtube.com/watch?v=abcdefghijk".equals(MediaLink.find("com.google.android.youtube","https://youtu.be/abcdefghijk?si=xyz",null)),"Shared short URL normalizes");
  String stream="https://rr1.googlevideo.com/videoplayback?itag=18";
  check(stream.equals(MediaLink.find("com.google.android.youtube",stream,null)),"Direct YouTube playback URL");
  check(MediaLink.find("com.google.android.youtube","https://googlevideo.com.other.org/videoplayback",null)==null,"Reject lookalike video host");
  TrackSource tracks=new TrackSource();
  check("A".equals(tracks.resolve("A","First","metadata:first")),"First video");
  check("metadata:second".equals(tracks.resolve("A","Second","metadata:second")),"Second title with old address");
  check("metadata:second".equals(tracks.resolve("B","Second","metadata:second")),"Late second address does not restart preparation");
  check("metadata:second".equals(tracks.resolve("B","Second","metadata:second")),"Repeated second snapshot");
  check(tracks.resolve("B","Third",null)==null,"Third title cannot reuse second address");
  check("C".equals(tracks.resolve("C","Third",null)),"Third address starts preparation");
  check("D".equals(tracks.resolve("D","Third",null)),"Distinct IDs with the same title");
  check("metadata:fourth".equals(tracks.resolve("D","Fourth","metadata:fourth")),"Fourth title while old address lingers");
  tracks.lookupFailed("metadata:fourth");
  check("E".equals(tracks.resolve("E","Fourth","metadata:fourth")),"New address after failed metadata lookup");
  check("https://www.twitch.tv/example".equals(MediaLink.twitchAddress("twitch://stream/example")),"Twitch deep link");
  check("https://www.twitch.tv/videos/123".equals(MediaLink.twitchAddress("twitch://video/123")),"Twitch VOD");
  check("https://www.twitch.tv/example".equals(MediaLink.twitchLive("@example",0)),"Twitch live artist");
  check(MediaLink.twitchLive("example",90000)==null,"VOD never replaced with live channel");
  check(MediaLink.twitchLive("not a login",0)==null,"No channel guess from title");
  check("https://m.example/play".equals(MediaLink.onlyStream(new Object[]{null,"https://m.example/play","https://m.example/play"})),"Unambiguous structured playback address");
  check(MediaLink.onlyStream(new Object[]{"content://media/private","A Odisseia"})==null,"Missing stream is not guessed from title");
  check(MediaLink.onlyStream(new Object[]{"https://m.example/a","https://m.example/b"})==null,"Ambiguous notification is skipped");
  String url="http://192.168.1.10:8765/control-ui?token=abcdefghijklmnopqrstuvwxyz_12345";
  check(PairingUrl.valid(url),"Valid local pairing shape");
  check(!PairingUrl.valid("https://evil.test/control-ui?token=abcdefghijklmnopqrstuvwxyz_12345"),"Non-FlowLink scheme rejected");
  check(!PairingUrl.valid(url.replace("/control-ui","/other")),"Wrong path rejected");
  check(!PairingUrl.valid(url+"&token=abcdefghijklmnopqrstuvwxyz_12345"),"Duplicate token rejected");
  check(!PairingUrl.valid(url.replace("abcdefghijklmnopqrstuvwxyz_12345","short")),"Short token rejected");
  check(!PairingUrl.valid("http://user:pw@192.168.1.10:8765/control-ui?token=abcdefghijklmnopqrstuvwxyz_12345"),"Credentials rejected");
  check(!PairingUrl.valid("http://192.168.1.10/control-ui?token=abcdefghijklmnopqrstuvwxyz_12345"),"Port required");
  BufferedImage image=ImageIO.read(new File(args[0]));int width=image.getWidth(),height=image.getHeight();int[] pixels=image.getRGB(0,0,width,height,null,0,width);Result result=new MultiFormatReader().decode(new BinaryBitmap(new HybridBinarizer(new RGBLuminanceSource(width,height,pixels))));
  check(result.getText().equals(url),"PC QR code decodes to the exact pairing URL");
  for(float density:new float[]{1,1.5f,2.75f,3.5f}){
   float panelWidth=300*density,cx=OverlayGeometry.closeX(panelWidth,density),cy=OverlayGeometry.closeY(density);
   check(OverlayGeometry.closeContains(panelWidth,density,cx,cy),"Close glyph center is tappable at every density");
   check(OverlayGeometry.closeContains(panelWidth,density,cx-23*density,cy+23*density),"Close target is at least 48 dp");
   check(!OverlayGeometry.closeContains(panelWidth,density,cx-25*density,cy),"Close does not intercept the title");
  }
  check(HandoffPolicy.canPause("video.app","video.app",false),"Pause only the transferred local player");
  check(!HandoffPolicy.canPause("video.app","video.app",true),"Never pause a remote PC/cast session");
  check(!HandoffPolicy.canPause("video.app","music.app",false),"Do not pause another app");
  check(!HandoffPolicy.canPause(null,"video.app",false),"Do not guess an unknown source");
  System.out.println(count+" native logic / QR checks passed");
 }
}
