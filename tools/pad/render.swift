// Renders pad.metal to raw floats: swift render.swift <out.raw> <width> <samples> [dial degrees] [x0 y0 w h]
import Foundation
import Metal

struct Params {
  var width: UInt32, height: UInt32, spp: UInt32, pass: UInt32
  var tilt: Float, dist: Float, viewW: Float, cx: Float, cy: Float
  var dial: Float, press: Float
  var x0: UInt32, y0: UInt32, fullW: UInt32, fullH: UInt32
}
let a = CommandLine.arguments
let env = ProcessInfo.processInfo.environment
func num(_ k: String, _ d: Float) -> Float { env[k].flatMap(Float.init) ?? d }
let full = Int(a[2])!, samples = Int(a[3])!
let dial = (a.count > 4 ? Float(a[4])! : 45) * .pi / 180
let fullH = Int((Float(full) * num("ASPECT", 1)).rounded())
let win = a.count > 8 ? a[5...8].map { Int($0)! } : [0, 0, full, fullH]
let here = URL(fileURLWithPath: a[0]).deletingLastPathComponent().path
let src = try String(contentsOfFile: (env["PAD_SRC"] ?? here) + "/pad.metal", encoding: .utf8)
let dev = MTLCreateSystemDefaultDevice()!
let lib = try dev.makeLibrary(source: src, options: nil)
let pipe = try dev.makeComputePipelineState(function: lib.makeFunction(name: "trace")!)
let queue = dev.makeCommandQueue()!
let w = win[2], h = win[3]
let buf = dev.makeBuffer(length: w * h * 28 * 4, options: .storageModeShared)!
memset(buf.contents(), 0, buf.length)
var p = Params(width: UInt32(w), height: UInt32(h), spp: 4, pass: 0,
  tilt: num("TILT", 10.5) * .pi / 180, dist: num("DIST", 900), viewW: num("VIEW", 134), cx: num("CX", 0), cy: num("CY", -0.5),
  dial: dial, press: num("PRESS", 0), x0: UInt32(win[0]), y0: UInt32(win[1]), fullW: UInt32(full), fullH: UInt32(fullH))
let start = Date()
let passes = max(2, samples / 8 * 2)
for i in 0..<passes {
  p.pass = UInt32(i)
  let cb = queue.makeCommandBuffer()!, e = cb.makeComputeCommandEncoder()!
  e.setComputePipelineState(pipe)
  e.setBytes(&p, length: MemoryLayout<Params>.stride, index: 0)
  e.setBuffer(buf, offset: 0, index: 1)
  e.dispatchThreads(MTLSize(width: w, height: h, depth: 1), threadsPerThreadgroup: MTLSize(width: 8, height: 8, depth: 1))
  e.endEncoding(); cb.commit(); cb.waitUntilCompleted()
  if let err = cb.error { print("GPU error:", err); exit(1) }
}
let f = buf.contents().bindMemory(to: Float.self, capacity: w * h * 28)
let k = 1 / Float(passes * 2)
for i in 0..<(w * h * 28) { f[i] *= k }
try Data(bytesNoCopy: buf.contents(), count: buf.length, deallocator: .none).write(to: URL(fileURLWithPath: a[1]))
print("\(w)x\(h), \(passes * 4) samples, \(String(format: "%.1f", -start.timeIntervalSinceNow)) s")
