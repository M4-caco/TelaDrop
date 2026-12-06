package app.flowlink.companion;

/** The drawn close glyph and its touch target always share one center. */
final class OverlayGeometry {
 static float closeX(float width,float density){return width-26*density;}
 static float closeY(float density){return 26*density;}
 static boolean closeContains(float width,float density,float x,float y){
  return Math.abs(x-closeX(width,density))<=24*density
      &&Math.abs(y-closeY(density))<=24*density;
 }
}
