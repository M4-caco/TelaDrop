/* Aqua Glass background: a slow pool-caustic net rendered on the GPU.
   It is the thing the glass bends: without detail behind it, glass reads as plain blur.
   API: AquaBackground.mount(canvas) · .setTheme('dark'|'light') · .setMotion(true|false) · .setIntensity(0..1) */
(function (global) {
  'use strict';

  var VERT = 'attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}';
  var FRAG = [
    'precision highp float;',
    'uniform vec2 uRes; uniform float uTime, uIntensity, uDepth;',
    'uniform vec3 uDeep, uShallow, uLight;',
    // Classic additive caustic: light folded through a moving water surface.
    'float caustic(vec2 uv, float t){',
    '  vec2 p = mod(uv*6.28318, 6.28318) - 250.0;',
    '  vec2 i = p; float c = 1.0; const float inten = 0.005;',
    '  for (int n = 0; n < 5; n++){',
    '    float tt = t * (1.0 - (3.5 / float(n+1)));',
    '    i = p + vec2(cos(tt - i.x) + sin(tt + i.y), sin(tt - i.y) + cos(tt + i.x));',
    '    c += 1.0/length(vec2(p.x/(sin(i.x+tt)/inten), p.y/(cos(i.y+tt)/inten)));',
    '  }',
    '  c /= 5.0; c = 1.17 - pow(c, 1.4);',
    '  return pow(abs(c), 8.0);',
    '}',
    'void main(){',
    '  vec2 uv = gl_FragCoord.xy / uRes;',
    '  vec2 q = vec2(uv.x * (uRes.x/uRes.y), uv.y);',
    '  float near = caustic(q * 0.85, uTime * 0.21);',
    '  float far  = caustic(q * 1.75 + 17.0, uTime * 0.13);',
    // Depth: a slow swell lifts the water line so the gradient breathes.
    '  float swell = uv.y * 0.78 + 0.11 * sin(uv.x * 2.1 + uTime * 0.09) + 0.05 * sin(uv.y * 3.3 - uTime * 0.07);',
    '  vec3 col = mix(uDeep, uShallow, smoothstep(0.0, 1.0, swell));',
    '  col += uLight * (near * 0.72 + far * 0.26) * uIntensity;',
    '  col += uLight * far * 0.05 * uDepth;',
    '  float v = length(uv - 0.5) * 1.22;',
    '  col *= 1.0 - 0.34 * v * v;',
    '  gl_FragColor = vec4(col, 1.0);',
    '}'
  ].join('\n');

  var THEMES = {
    dark:  { deep: [0.007, 0.031, 0.055], shallow: [0.027, 0.098, 0.133], light: [0.286, 0.831, 0.890], depth: 1.0 },
    light: { deep: [0.513, 0.706, 0.800], shallow: [0.839, 0.918, 0.961], light: [0.98, 1.0, 1.0], depth: 0.58 }
  };

  function compile(gl, type, src) {
    var s = gl.createShader(type);
    gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    return s;
  }

  var AquaBackground = {
    mount: function (canvas, opts) {
      opts = opts || {};
      var gl = canvas.getContext('webgl', { antialias: false, depth: false, alpha: false, powerPreference: 'low-power' })
            || canvas.getContext('experimental-webgl');
      if (!gl) { canvas.classList.add('aqua-fallback'); return null; }

      var prog = gl.createProgram();
      try {
        gl.attachShader(prog, compile(gl, gl.VERTEX_SHADER, VERT));
        gl.attachShader(prog, compile(gl, gl.FRAGMENT_SHADER, FRAG));
        gl.linkProgram(prog);
        if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
      } catch (e) { canvas.classList.add('aqua-fallback'); return null; }
      gl.useProgram(prog);

      var buf = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
      var loc = gl.getAttribLocation(prog, 'p');
      gl.enableVertexAttribArray(loc);
      gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);

      var U = {};
      ['uRes', 'uTime', 'uIntensity', 'uDepth', 'uDeep', 'uShallow', 'uLight'].forEach(function (n) {
        U[n] = gl.getUniformLocation(prog, n);
      });

      var reduced = global.matchMedia && global.matchMedia('(prefers-reduced-motion: reduce)').matches;
      var state = { theme: opts.theme || 'dark', intensity: opts.intensity == null ? 0.55 : opts.intensity,
                    motion: opts.motion == null ? !reduced : opts.motion, time: 0, raf: 0, last: 0, dirty: true };
      // Half resolution: caustics are soft, and this keeps a laptop GPU idle.
      var SCALE = 0.5, MIN_FRAME = 1000 / 30;

      function resize() {
        var w = Math.max(1, Math.round(canvas.clientWidth * SCALE));
        var h = Math.max(1, Math.round(canvas.clientHeight * SCALE));
        if (canvas.width !== w || canvas.height !== h) {
          canvas.width = w; canvas.height = h; gl.viewport(0, 0, w, h); state.dirty = true;
        }
      }

      function draw() {
        var t = THEMES[state.theme] || THEMES.dark;
        gl.uniform2f(U.uRes, canvas.width, canvas.height);
        gl.uniform1f(U.uTime, state.time);
        gl.uniform1f(U.uIntensity, state.intensity);
        gl.uniform1f(U.uDepth, t.depth);
        gl.uniform3fv(U.uDeep, t.deep);
        gl.uniform3fv(U.uShallow, t.shallow);
        gl.uniform3fv(U.uLight, t.light);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
        state.dirty = false;
      }

      function frame(now) {
        state.raf = requestAnimationFrame(frame);
        if (now - state.last < MIN_FRAME) return;
        var dt = state.last ? Math.min(0.1, (now - state.last) / 1000) : 0;
        state.last = now;
        if (state.motion) { state.time += dt; state.dirty = true; }
        if (state.dirty) { resize(); draw(); }
      }

      function start() { if (!state.raf) { state.last = 0; state.raf = requestAnimationFrame(frame); } }
      function stop() { cancelAnimationFrame(state.raf); state.raf = 0; }

      global.addEventListener('resize', function () { state.dirty = true; });
      document.addEventListener('visibilitychange', function () { document.hidden ? stop() : start(); });
      resize(); draw(); start();

      var api = {
        setTheme: function (v) { state.theme = v; state.dirty = true; },
        setMotion: function (v) { state.motion = !!v; state.dirty = true; },
        setIntensity: function (v) { state.intensity = v; state.dirty = true; },
        stop: stop, start: start
      };
      AquaBackground.current = api;
      return api;
    }
  };

  global.AquaBackground = AquaBackground;
})(window);
