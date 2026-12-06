package app.flowlink.companion;
import java.util.LinkedHashMap;
import java.util.Locale;

/** Handles YouTube updating its title and playback address in separate callbacks. */
final class TrackSource {
 private final LinkedHashMap<String,String> titlesByAddress=new LinkedHashMap<>();
 private String currentTitle="", currentSource, lateAddress;
 void lookupFailed(String source){
  if(source!=null&&source.equals(currentSource)&&source.startsWith("metadata:")){
   currentSource=null;lateAddress=null;
  }
 }
 String resolve(String address,String title,String metadata){
  String label=title==null?"":title.trim().toLowerCase(Locale.ROOT);
  if(label.isEmpty())return address;
  String owner=address==null?null:titlesByAddress.get(address);
  boolean stale=owner!=null&&!owner.equals(label);
  String result=stale||address==null?metadata:address;
  // Keep a metadata lookup stable when the new address arrives after the title.
  if(label.equals(currentTitle)&&currentSource!=null&&currentSource.startsWith("metadata:")&&
     (address==null||stale||(owner==null&&lateAddress==null)||address.equals(lateAddress)))result=currentSource;
  if(!label.equals(currentTitle))lateAddress=null;
  if(address!=null&&!stale){
   titlesByAddress.put(address,label);
   if(titlesByAddress.size()>32)titlesByAddress.remove(titlesByAddress.keySet().iterator().next());
   if(label.equals(currentTitle)&&currentSource!=null&&currentSource.startsWith("metadata:")&&
      result!=null&&currentSource.equals(result))lateAddress=address;
  }
  currentTitle=label;currentSource=result;
  return result;
 }
}
