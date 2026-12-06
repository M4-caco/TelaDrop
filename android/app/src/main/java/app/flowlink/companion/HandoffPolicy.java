package app.flowlink.companion;
/** A phone pause must never propagate to a remote (cast) player. */
final class HandoffPolicy {
 static boolean canPause(String target,String owner,boolean remote){
  return target!=null&&target.equals(owner)&&!remote;
 }
}
