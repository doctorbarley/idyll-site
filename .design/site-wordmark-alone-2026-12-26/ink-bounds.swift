// Prints the ink bounds of an SVG drawn into a W x H box (as CSS "contain", left center),
// in CSS pixels. Usage: swift ink-bounds.swift <svg> <W> <H>
import AppKit
let a = CommandLine.arguments
let img = NSImage(contentsOf: URL(fileURLWithPath: a[1]))!
let W = Double(a[2])!, H = Double(a[3])!, s = 20.0
let pw = Int(W * s), ph = Int(H * s)
let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: pw, pixelsHigh: ph, bitsPerSample: 8,
    samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
NSGraphicsContext.saveGraphicsState()
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
let ratio = img.size.width / img.size.height
var dw = Double(pw), dh = dw / ratio
if dh > Double(ph) { dh = Double(ph); dw = dh * ratio }
img.draw(in: NSRect(x: 0, y: (Double(ph) - dh) / 2, width: dw, height: dh))
NSGraphicsContext.restoreGraphicsState()
var minX = pw, maxX = -1, minY = ph, maxY = -1
for y in 0..<ph { for x in 0..<pw where rep.colorAt(x: x, y: y)!.alphaComponent > 0.1 {
    minX = min(minX, x); maxX = max(maxX, x); minY = min(minY, y); maxY = max(maxY, y) } }
// colorAt's y runs top-down.
print(String(format: "box %.0fx%.0f: ink x %.2f..%.2f, y %.2f..%.2f (from top); ink centre y %.2f, box centre %.2f",
    W, H, Double(minX)/s, Double(maxX+1)/s, Double(minY)/s, Double(maxY+1)/s,
    (Double(minY)+Double(maxY+1))/2/s, H/2))
