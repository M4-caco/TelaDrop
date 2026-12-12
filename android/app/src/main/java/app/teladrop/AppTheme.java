package app.teladrop;

import android.graphics.Color;
import org.json.JSONObject;

final class AppTheme {
 static final String BRAND="#36CFE0";
 static int cached(android.content.Context context){
  return Color.parseColor(context.getSharedPreferences("ui",0).getString("theme",AppTheme.BRAND));
 }
 static void remember(android.content.Context context,String value){
  if(value==null||!value.matches("#[0-9a-fA-F]{6}"))return;
  android.content.SharedPreferences prefs=context.getSharedPreferences("ui",0);
  if(!value.equalsIgnoreCase(prefs.getString("theme","")))prefs.edit().putString("theme",value).apply();
 }
 static int accent(JSONObject state) {
  try {return Color.parseColor(state.getString("preview_color"));}
  catch(Exception ignored) {return 0xff36CFE0;}
 }
 static int tint(int accent,int base,float amount) {
  return Color.rgb(Math.round(Color.red(base)*(1-amount)+Color.red(accent)*amount),
   Math.round(Color.green(base)*(1-amount)+Color.green(accent)*amount),
   Math.round(Color.blue(base)*(1-amount)+Color.blue(accent)*amount));
 }
}
