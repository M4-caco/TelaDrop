package app.flowlink.companion;
import android.app.*;
import android.os.Bundle;
import android.content.*;
import android.provider.Settings;
import android.widget.Toast;
import java.util.regex.*;
/** One-tap fallback: prepare the exact shared link without opening the full controller. */
public class ShareActivity extends Activity {
 @Override public void onCreate(Bundle state){super.onCreate(state);boolean external=Intent.ACTION_VIEW.equals(getIntent().getAction());String text=external?getIntent().getDataString():getIntent().getStringExtra(Intent.EXTRA_TEXT);Matcher match=Pattern.compile("https?://[^\\s<>]+",Pattern.CASE_INSENSITIVE).matcher(text==null?"":text);if(!match.find()){Toast.makeText(this,"Compartilhe o link de um video.",Toast.LENGTH_LONG).show();finish();return;}if(Connection.saved(this)==null||!Settings.canDrawOverlays(this)){startActivity(new Intent(this,MainActivity.class).putExtra("pending_uri",match.group()).putExtra("external_video",external).putExtra("return_pkg",android.net.Uri.parse(match.group()).getHost()!=null && ("twitch.tv".equals(android.net.Uri.parse(match.group()).getHost())||android.net.Uri.parse(match.group()).getHost().endsWith(".twitch.tv"))?"tv.twitch.android.app":null));Toast.makeText(this,"Conecte ao PC e ative o botao flutuante.",Toast.LENGTH_LONG).show();finish();return;}Intent prepare=new Intent(this,FloatingService.class).setAction("PREPARE_SHARED").putExtra("uri",match.group()).putExtra("external_video",external);try{startForegroundService(prepare);Toast.makeText(this,"Preparando no botao flutuante…",Toast.LENGTH_SHORT).show();}catch(Exception e){Toast.makeText(this,"Abra o MultiClean e ative o botao flutuante.",Toast.LENGTH_LONG).show();}finish();}
}
