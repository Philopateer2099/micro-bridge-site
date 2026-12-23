// The Codex Micro as our own 3D model, in millimetres, and a small path tracer for it.
// x is right, y is towards the back of the pad, z is up. z = 0 is the top of the circuit board.
#include <metal_stdlib>
using namespace metal;

struct Params {
  uint width, height, spp, pass;
  float tilt, dist, viewW, cx, cy;   // camera: tilt from straight down, distance, mm across, centre
  float dial;                        // the dial's turn, in radians
  float press;                       // how far everything that moves is pushed down, in mm
  uint x0, y0, fullW, fullH;         // the window of the full picture this render covers
  int gw, gh, small;                 // cells across and down; small: a piece of the pad in a case of its own
  float hx, hy, cr, px, py, pr;      // half sizes and corners of the case and of the circuit board
  float zb, desk;                    // the bottom of the case, and the desk
  int grid[16];                      // what is in each cell, row by row from the back
};

constant float PITCH = 19.0;

enum Mat { WHITE, PLATE, BLACK, RUBBER, DIALM, STEEL, HOUSING, STEM, CORE, FOOT, CHIP, DESKM };

// ---------- random numbers ----------
struct Rng { uint s; };
inline uint pcg(thread Rng& r) { uint o = r.s; r.s = o * 747796405u + 2891336453u; uint w = ((o >> ((o >> 28) + 4)) ^ o) * 277803737u; return (w >> 22) ^ w; }
inline float rnd(thread Rng& r) { return float(pcg(r) >> 8) * (1.0 / 16777216.0); }

// ---------- shapes ----------
inline float smin(float a, float b, float k) { float h = max(k - abs(a - b), 0.0) / k; return min(a, b) - h * h * k * 0.25; }
inline float smax(float a, float b, float k) { return -smin(-a, -b, k); }
inline float rect(float2 p, float2 h, float r) { float2 q = abs(p) - h + r; return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r; }
// A 2D shape pulled up from z0 to z1 with rounded edges.
inline float prism(float d, float z, float z0, float z1, float r) {
  float2 w = float2(d + r, abs(z - 0.5 * (z0 + z1)) - 0.5 * (z1 - z0) + r);
  return min(max(w.x, w.y), 0.0) + length(max(w, 0.0)) - r;
}

constant float CAP0 = 4.6, CAP1 = 10.7;

// A keycap: walls that lean in, soft edges, and a shallow dish. ex is half the extra width of a wide key.
inline float capOuter(float3 p, float ex) {
  float t = saturate((p.z - CAP0) / (CAP1 - CAP0));
  float hw = mix(8.8, 8.25, t);
  float d = prism(rect(p.xy, float2(hw + ex, hw), 4.1), p.z, CAP0, CAP1, 0.75);
  float3 q = float3(max(abs(p.x) - ex, 0.0), p.y, p.z);
  const float R = 6.5, D = 1.0, S = (R * R + D * D) / (2.0 * D);
  float dish = length(q - float3(0, 0, CAP1 - D + S)) - S;
  return smax(d, -dish, 0.4);
}
inline float capClear(float3 p) {
  float o = capOuter(p, 0);
  float in = prism(rect(p.xy, float2(6.95), 2.3), p.z, CAP0 - 3.0, CAP1 - 2.2, 0.45);
  return smax(o, -in, 0.25);
}

// The grid (4 by 4 on the whole pad). Each thing stays inside its own cell, so a point only has to look at one
// cell and at how far the next cell is. 0-5 clear keys, 10-14 white keys, 15 the wide key (two cells), 20 dial, 21 stick, 22 nothing.
struct Cell { int id; float3 q; float next; };
inline Cell cellAt(float3 p, constant Params& P) {
  float2 G = float2(P.gw, P.gh);
  float2 g = clamp(floor(float2(p.x / PITCH + G.x * 0.5, G.y * 0.5 - p.y / PITCH)), 0.0, G - 1.0);
  int n0 = int(g.y) * P.gw + int(g.x), id = P.grid[n0];
  float2 c = float2((g.x - (G.x - 1) * 0.5) * PITCH, ((G.y - 1) * 0.5 - g.y) * PITCH), h = float2(PITCH * 0.5);
  float l = g.x > 0 ? 1.0 : 0.0, r = g.x < G.x - 1 ? 1.0 : 0.0;
  if (id == 15) {
    bool second = g.x > 0 && P.grid[n0 - 1] == 15;
    c.x += second ? -PITCH * 0.5 : PITCH * 0.5; h.x = PITCH;
    l = (second ? g.x > 1 : g.x > 0) ? 1.0 : 0.0; r = (second ? g.x < G.x - 1 : g.x < G.x - 2) ? 1.0 : 0.0;
  }
  float2 q = p.xy - c;
  float n = 1e9;
  if (l > 0) n = min(n, abs(q.x + h.x)); if (r > 0) n = min(n, abs(h.x - q.x));
  if (g.y > 0) n = min(n, abs(h.y - q.y)); if (g.y < G.y - 1) n = min(n, abs(q.y + h.y));
  return { id, float3(q, p.z), n + 0.42 };
}

struct Hit { float d; int m; };
inline void put(thread Hit& h, float d, int m) { if (d < h.d) { h.d = d; h.m = m; } }

inline float caseShape(float3 p, constant Params& P) {
  float r2 = rect(p.xy, float2(P.hx, P.hy), P.cr);
  float d = prism(r2, p.z, P.zb, 2.4, P.small ? 1.1 : 1.3);
  // the seam between the two halves
  if (!P.small) d = smax(d, -(length(float2(r2, p.z + 6.2)) - 0.45), 0.3);
  // the well the circuit board sits in
  float well = prism(rect(p.xy, float2(P.px, P.py) + 0.3, P.pr + 0.3), p.z, P.zb + 3.0, 20.0, 0.5);
  return smax(d, -well, 0.6);
}

inline float clearCaps(float3 p, constant Params& P) {
  p.z += P.press;
  float b = P.small ? length(max(abs(p - float3(0, 0, 7.9)) - float3(P.gw * 9.5 - 0.4, P.gh * 9.5 - 0.4, 3.4), 0.0))
                    : length(max(abs(p - float3(0, 19, 7.9)) - float3(37.6, 18.6, 3.4), 0.0));
  if (b > 1.0) return b;
  Cell c = cellAt(p, P);
  if (c.id > 5) return max(c.next, b);
  return min(capClear(c.q), c.next);
}

Hit solids(float3 p, constant Params& P) {
  Hit h = { 1e9, DESKM };
  put(h, p.z - P.desk, DESKM);
  if (p.z > 17.5) { put(h, p.z - 16.5, WHITE); return h; }
  put(h, prism(rect(p.xy, float2(P.px, P.py), P.pr), p.z, -1.6, 0.0, 0.12), PLATE);
  if (p.z < 1.0) {
    put(h, prism(rect(p.xy, float2(P.px, P.py) - 2.0, max(P.pr - 1.0, 0.5)), p.z, P.zb + 3.4, -1.6, 0.4), CORE);
    if (!P.small) put(h, prism(length(p.xy) - 39.0, p.z, P.desk, -13.02, 0.6), FOOT);
  }
  // the grid: keys, dial, stick
  float gb = length(max(abs(p - float3(0, 0, 8)) - float3(P.gw * 9.5 - 0.3, P.gh * 9.5 - 0.3, 8.1), 0.0));
  if (gb > 1.0) put(h, gb, WHITE);
  else {
    Cell c = cellAt(p, P);
    float3 q = c.q;
    put(h, c.next, WHITE);
    if (c.id < 6) {
      put(h, prism(rect(q.xy, float2(6.9), 1.0), q.z, 0.0, 4.6, 0.3), HOUSING + 100 * (c.id + 1));
      q.z += P.press;
      float cross = min(rect(q.xy, float2(1.9, 0.62), 0.2), rect(q.xy, float2(0.62, 1.9), 0.2));
      put(h, prism(length(q.xy) - 2.75, q.z, 4.0, 7.7, 0.2), STEM);
      put(h, prism(cross, q.z, 4.0, 8.2, 0.1), STEM + 1000);
    } else if (c.id < 16) {
      float ex = c.id == 15 ? 9.5 : 0.0;
      put(h, capOuter(q + float3(0, 0, P.press), ex), WHITE);
      float2 k = ex > 0 ? float2(abs(q.x) - 9.5, q.y) : q.xy;
      put(h, prism(rect(k, float2(7.0), 0.9), q.z, 0.0, 4.4, 0.3), BLACK);
    } else if (c.id == 20) { // the dial: a white knob, half of its top cut down to a ramp
      float co = cos(P.dial), si = sin(P.dial);
      float u = co * q.x - si * q.y;
      put(h, prism(rect(q.xy, float2(6.6), 0.6), q.z, 0.0, 1.3, 0.1), BLACK);
      q.z += min(P.press, 1.1);
      float d = prism(length(q.xy) - 8.7, q.z, 1.2, 16.0, 0.35);
      float ramp = (16.0 - 3.5 + 0.33 * u - q.z) * 0.95;
      put(h, smax(d, min(-ramp, u), 0.3), DIALM);
    } else if (c.id == 21) { // the stick
      float2 a = abs(q.xy);
      float oct = max(rect(q.xy, float2(8.7), 0.3), (a.x + a.y - 14.6) * 0.7071);
      put(h, prism(oct, q.z, 0.0, 4.4, 0.15), STEEL);
      q.z += min(P.press, 1.1);
      put(h, prism(length(q.xy) - 4.6, q.z, 4.0, 9.6, 0.2), WHITE);
      float cap = prism(length(q.xy) - 6.9, q.z, 9.3, 13.4, 1.0);
      cap = smax(cap, -(length(q - float3(0, 0, 13.4 - 0.7 + 26.0)) - 26.0), 0.8);
      float2 g = float2(q.x + q.y, q.x - q.y) * 0.7071;
      float bar = min(rect(float2(abs(g.x) - 3.6, g.y), float2(1.25, 0.22), 0.2), rect(float2(abs(g.y) - 3.6, g.x), float2(1.25, 0.22), 0.2));
      put(h, smin(cap, prism(bar, q.z, 12.0, 13.38, 0.1), 0.25), RUBBER);
    }
  }
  if (!P.small) { // screws: black socket heads
    float3 q = float3(abs(p.xy) - float2(39.3, 38.4), p.z);
    float bb = length(max(abs(q - float3(0, 0, 1.6)) - float3(2.6, 2.6, 1.7), 0.0));
    if (bb > 0.6) put(h, bb, BLACK);
    else {
      float d = prism(length(q.xy) - 2.5, q.z, 0.0, 3.2, 0.3);
      float2 a = abs(q.xy);
      float hex = max(a.x * 0.866 + a.y * 0.5, a.y) - 1.25;
      put(h, max(d, -prism(hex, q.z, 1.4, 5.0, 0.02)), BLACK);
    }
  }
  if (!P.small) { // three status lights on the board, not lit
    float3 q = p - float3(-38.4, -29.5, 0);
    q.y -= 3.3 * clamp(round(q.y / 3.3), -1.0, 1.0);
    put(h, prism(rect(q.xy, float2(1.45, 0.72), 0.1), q.z, 0.0, 0.6, 0.08), CHIP);
  }
  return h;
}

// ---------- materials ----------
struct Surf { float3 albedo; float rough; float f0; bool metal; };
Surf surface(int id, float3 p, constant Params& P) {
  Surf s = { float3(0.8), 0.4, 0.04, false };
  int m = id % 100;
  bool alt = id >= 1000;
  switch (m) {
    case WHITE: s.albedo = float3(0.85, 0.855, 0.86); s.rough = 0.42; break;
    case DIALM: s.albedo = float3(0.85, 0.855, 0.86); s.rough = 0.34; break;
    case PLATE: {
      s.albedo = float3(0.79, 0.80, 0.815); s.rough = 0.2;
      if (P.small) break;
      float e = rect(p.xy, float2(43.2), 3.6);
      if (abs(e) < 0.13) s.albedo *= 0.84;
      float2 q = p.xy - float2(-28.5, -28.5); float r = length(q);
      if (r < 4.1) { s.albedo = float3(0.004); s.rough = 0.12; s.f0 = 0.025; }
      else if (r < 6.5) s.albedo *= 1.06;
      else if (r < 6.7) s.albedo *= 0.82;
      // the printed arrow at the back edge
      float2 a = p.xy - float2(0, 40.6);
      float w = 0.17;
      float ar = min(rect(a, float2(w, 1.75), w), rect(float2(abs(a.x) * 0.7071 + (a.y - 1.72) * 0.7071, abs(a.x) * 0.7071 - (a.y - 1.72) * 0.7071 - 1.05), float2(w, 1.2), w));
      if (ar < 0.0) s.albedo = float3(0.03);
      break;
    }
    case BLACK: s.albedo = float3(0.010); s.rough = 0.4; s.f0 = 0.03; break;
    case RUBBER: s.albedo = float3(0.009); s.rough = 0.55; s.f0 = 0.022; break;
    case STEEL: {
      s.albedo = float3(0.62, 0.62, 0.61); s.rough = 0.4; s.metal = true;
      float2 q = abs(cellAt(p, P).q.xy);
      float edge = max(q.x, q.y), along = min(q.x, q.y);
      if (edge > 7.9 && fract(along / 2.9 + 0.25) < 0.5 && along < 6.0) { s.albedo = float3(0.02); s.metal = false; }
      if (p.z < 3.6) { s.albedo *= 0.35; }
      break;
    }
    case HOUSING: s.albedo = float3(0.66, 0.67, 0.69); s.rough = 0.4; break;
    case STEM: s.albedo = alt ? float3(0.60, 0.62, 0.86) : float3(0.42, 0.44, 0.70); s.rough = 0.4; break;
    case CORE: s.albedo = float3(0.92); s.rough = 0.6; break;
    case FOOT: s.albedo = float3(0.75, 0.76, 0.77); s.rough = 0.35; s.metal = true; break;
    case CHIP: {
      float x = abs(p.x + 38.4);
      s.albedo = x > 0.95 ? float3(0.75) : float3(0.80, 0.68, 0.30); s.rough = 0.3; break;
    }
    default: s.albedo = float3(0.02); s.rough = 0.5; break;
  }
  return s;
}

// The room: one large soft light behind the pad on the left, a dim ceiling, a thin light on the right, and one low behind.
constant float2 KEYH = float2(1.10, 0.85);
inline void keyAxes(thread float3& k, thread float3& kx, thread float3& ky) { k = normalize(float3(-0.52, 0.62, 0.80)); kx = normalize(cross(float3(0, 0, 1), k)); ky = cross(k, kx); }
inline float3 keyAt(float2 q) { return float3(1.0, 0.985, 0.96) * 2.1 * smoothstep(0.20, -0.20, rect(q, float2(0.90, 0.65), 0.25)); }
float3 room(float3 d, bool withKey) {
  float3 L = float3(0.34, 0.345, 0.355) * (0.8 + 0.35 * saturate(d.z));
  float3 k, kx, ky; keyAxes(k, kx, ky);
  float c = dot(d, k);
  if (c > 0 && withKey) L += keyAt(float2(dot(d, kx), dot(d, ky)) / c);
  const float3 f = normalize(float3(0.92, -0.25, 0.42));
  const float3 fx = normalize(cross(float3(0, 0, 1), f)), fy = cross(f, fx);
  c = dot(d, f);
  if (c > 0) {
    float2 q = float2(dot(d, fx), dot(d, fy)) / c;
    L += float3(0.92, 0.96, 1.0) * 1.6 * smoothstep(0.08, -0.08, rect(q, float2(0.55, 0.10), 0.05));
  }
  // low and wide behind the pad: it goes through the frosted case and draws its edges
  const float3 g = normalize(float3(-0.25, 0.93, 0.20));
  const float3 gx = normalize(cross(float3(0, 0, 1), g)), gy = cross(g, gx);
  c = dot(d, g);
  if (c > 0) {
    float2 q = float2(dot(d, gx), dot(d, gy)) / c;
    L += float3(0.97, 0.98, 1.0) * 2.6 * smoothstep(0.10, -0.10, rect(q, float2(0.9, 0.16), 0.08));
  }
  return L;
}

// The table is white to every ray but the camera's own: the frosted case gets light from below, as it
// does in a studio, while the page still sees a dark desk. Right under the pad there is less of it.
inline float3 table(float2 p, constant Params& P) { return (P.small ? 0.78 : 1.0) * float3(1.85, 1.885, 1.95) * (0.16 + 0.84 * smoothstep(-13.0, 15.0, rect(p, float2(P.hx, P.hy), P.cr))); }

// ---------- tracing ----------
constant float EPS = 0.012;
// Is there a clear path to the key light? Clear plastic counts as in the way: rays through it are followed instead.
bool open(float3 p, float3 d, constant Params& P) {
  float t = 0.02;
  for (int i = 0; i < 90; i++) {
    float3 q = p + d * t;
    if (q.z > 17.45) return true;
    float e = min(solids(q, P).d, min(clearCaps(q, P), caseShape(q, P)));
    if (e < EPS * 0.4) return false;
    t += e * 0.95;
  }
  return false;
}
inline float3 frame(float3 n, float3 v) {
  float s = n.z >= 0 ? 1.0 : -1.0, a = -1.0 / (s + n.z), b = n.x * n.y * a;
  return v.x * float3(1 + s * n.x * n.x * a, s * b, -s * n.x) + v.y * float3(b, s + n.y * n.y * a, -n.y) + v.z * n;
}
inline float3 cosine(float3 n, thread Rng& r) { float a = 6.2831853 * rnd(r), u = rnd(r), s = sqrt(u); return frame(n, float3(s * cos(a), s * sin(a), sqrt(1 - u))); }
inline float3 ggx(float3 n, float rough, thread Rng& r) {
  float al = rough * rough, u = rnd(r), a = 6.2831853 * rnd(r);
  float c = sqrt((1 - u) / (1 + (al * al - 1) * u)), s = sqrt(max(0.0, 1 - c * c));
  return frame(n, float3(s * cos(a), s * sin(a), c));
}
inline float fresnel(float c, float eta) { // eta = n1 / n2
  float s2 = eta * eta * (1 - c * c);
  if (s2 >= 1) return 1;
  float t = sqrt(1 - s2);
  float a = (eta * c - t) / (eta * c + t), b = (c - eta * t) / (c + eta * t);
  return 0.5 * (a * a + b * b);
}
inline float medium(float3 p, int k, constant Params& P) { return k == 1 ? clearCaps(p, P) : caseShape(p, P); }
inline float3 normalOf(float3 p, int k, constant Params& P) {
  const float2 e = float2(1, -1) * 0.02;
  #define F(q) (k == 0 ? solids(q, P).d : medium(q, k, P))
  return normalize(e.xyy * F(p + e.xyy) + e.yyx * F(p + e.yyx) + e.yxy * F(p + e.yxy) + e.xxx * F(p + e.xxx));
}

constant float3 SIG_S[3] = { float3(0), float3(0.05), float3(0.034) };
constant float3 SIG_A[3] = { float3(0), float3(0.0010, 0.0007, 0.0005), float3(0.0002, 0.0001, 0.0) };

// out: 0-2 pad colour, 3 pad coverage, 4 light on the desk, 5-10 light from each Agent Key, 11 desk weight, 12 shine on the clear caps, 13 spare
// even and odd passes are kept apart, so the noise can be measured and taken out
kernel void trace(constant Params& P [[buffer(0)]], device float* out [[buffer(1)]], uint2 px [[thread_position_in_grid]]) {
  Rng r = { (px.x + P.x0) * 1973u + (px.y + P.y0) * 9277u * 7u + P.pass * 26699u + 1u };
  pcg(r); r.s ^= P.pass * 0x9E3779B9u; pcg(r);
  float acc[14]; for (int i = 0; i < 14; i++) acc[i] = 0;
  float st = sin(P.tilt), ct = cos(P.tilt);
  float3 fwd = float3(0, st, -ct), up = float3(0, ct, st), right = float3(1, 0, 0);
  float3 eye = float3(P.cx, P.cy, 0) - fwd * P.dist;

  for (uint n = 0; n < P.spp; n++) {
    // a slightly wide pixel filter, so edges stay clean
    float2 j = float2(rnd(r) + rnd(r), rnd(r) + rnd(r)) * 0.75 - 0.25;
    float2 s = (float2(px + uint2(P.x0, P.y0)) + j) / float(P.fullW) - float2(0.5, 0.5 * float(P.fullH) / float(P.fullW));
    float3 rd = normalize(fwd * P.dist + right * s.x * P.viewW - up * s.y * P.viewW);
    float3 ro = eye + rd * ((17.4 - eye.z) / rd.z);
    float3 thr = 1; int in = 0; bool onDesk = false, gloss = false; bool first = true, seeKey = true;
    float3 L = 0;

    for (int b = 0; b < 90; b++) {
      float maxT = 1e9;
      if (in > 0) maxT = -log(1 - rnd(r)) / SIG_S[in].x;
      float t = 0; int hit = -1, kind = 0; bool gone = false, scattered = false;
      for (int i = 0; i < 160; i++) {
        float3 p = ro + rd * t;
        if (in == 0 && ((p.z > 17.45 && rd.z > 0) || p.z < P.desk - 1)) { gone = true; break; }
        Hit h = solids(p, P);
        float a = clearCaps(p, P), c = caseShape(p, P);
        float d = h.d; hit = h.m; kind = 0;
        if (in == 1) a = -a; else if (in == 2) c = -c;
        if (a < d) { d = a; kind = 1; }
        if (c < d) { d = c; kind = 2; }
        if (d < EPS * 0.5) break;
        t += d * 0.93;
        if (t > maxT) { t = maxT; scattered = true; break; }
        if (t > 400) { gone = true; break; }
      }
      if (in > 0) thr *= exp(-SIG_A[in] * t);
      if (gone) { L += thr * room(rd, seeKey); if (first) onDesk = true; break; }
      ro += rd * t;
      if (scattered) {
        float z = 1 - 2 * rnd(r), a = 6.2831853 * rnd(r), q = sqrt(max(0.0, 1 - z * z));
        rd = float3(q * cos(a), q * sin(a), z);
      } else if (kind == 0) {
        int m = hit % 100;
        if (m == HOUSING) {
          // The clear switch housing carries the light up from an LED at its back edge.
          int k = hit / 100 - 1;
          float2 q = cellAt(ro, P).q.xy;
          float e = ro.z > 4.2 ? 0.085 + 2.7 * exp(-length_squared((q - float2(0, 4.3)) * float2(0.72, 1.0)) / 7.0) : 0.12 * ro.z / 4.2;
          acc[5 + k] += min((thr.x + thr.y + thr.z) / 3, 4.0) * e;
        }
        if (m == STEM) {
          // The stem is clear too: it takes up some of the light around it.
          Cell c = cellAt(ro, P);
          acc[5 + c.id] += min((thr.x + thr.y + thr.z) / 3, 4.0) * (hit >= 1000 ? 0.30 : 0.20);
        }
        if (m == DESKM && !first && !onDesk) { L += thr * table(ro.xy, P); break; }
        float3 nn = normalOf(ro, 0, P); bool diffuse = false;
        if (dot(nn, rd) > 0) nn = -nn;
        if (m == DESKM && first) { onDesk = true; }
        Surf f = surface(hit, ro, P);
        float3 h = ggx(nn, f.rough, r);
        float c = saturate(-dot(rd, h));
        if (f.metal) {
          rd = reflect(rd, h); thr *= f.albedo + (1 - f.albedo) * pow(1 - c, 5.0);
          if (dot(rd, nn) <= 0) break;
        } else if (rnd(r) < f.f0 + (1 - f.f0) * pow(1 - c, 5.0) && !(m == DESKM)) {
          rd = reflect(rd, h);
          if (dot(rd, nn) <= 0) break;
        } else {
          thr *= f.albedo;
          float2 q = (float2(rnd(r), rnd(r)) * 2 - 1) * KEYH;
          float3 k, kx, ky; keyAxes(k, kx, ky);
          float3 v = k + kx * q.x + ky * q.y; float il = 1 / length(v); v *= il;
          float cs = dot(v, nn);
          float3 Le = keyAt(q);
          if (cs > 0 && Le.x > 0 && open(ro + nn * EPS * 1.5, v, P)) L += thr * Le * cs * il * il * il * (4 * KEYH.x * KEYH.y / 3.14159265);
          diffuse = true;
          rd = cosine(nn, r);
        }
        seeKey = !diffuse;
        ro += nn * EPS * 1.5;
      } else {
        float3 nn = normalOf(ro, kind, P);
        bool leaving = in == kind; seeKey = true;
        if (leaving) nn = -nn;
        if (dot(nn, rd) > 0) { ro += rd * EPS * 2; if (leaving) in = 0; else in = kind; first = false; continue; }
        float3 h = ggx(nn, kind == 1 ? 0.13 : 0.28, r);
        float c = saturate(-dot(rd, h));
        float eta = leaving ? 1.5 : 1.0 / 1.5;
        if (rnd(r) < fresnel(c, eta)) {
          if (first && kind == 1) gloss = true;
          rd = reflect(rd, h);
          if (dot(rd, nn) <= 0) rd = cosine(nn, r);
          ro += nn * EPS * 1.5;
        } else {
          float3 q = refract(rd, h, eta);
          if (dot(q, nn) >= 0 || length_squared(q) < 0.5) q = -cosine(nn, r);
          rd = normalize(q);
          ro -= nn * EPS * 1.5;
          in = leaving ? 0 : kind;
        }
      }
      first = false;
      if (b > 5) { float q = min(max3(thr.x, thr.y, thr.z), 0.97); if (rnd(r) > q) break; thr /= q; }
    }
    if (onDesk) { acc[4] += (L.x + L.y + L.z) / 3; acc[11] += 1; }
    else { L = min(L, 12.0); acc[0] += L.x; acc[1] += L.y; acc[2] += L.z; acc[3] += 1; if (gloss) acc[12] += (L.x + L.y + L.z) / 3; }
  }
  uint o = ((P.pass & 1) * P.width * P.height + px.y * P.width + px.x) * 14;
  for (int i = 0; i < 14; i++) out[o + i] += acc[i];
}
