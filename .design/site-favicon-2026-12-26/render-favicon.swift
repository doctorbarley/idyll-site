// Renders one favicon size as images/favicon-32.png was made (e642f25): the app's symbol
// (app repo design/icon-symbol.pdf) in #49392F, 84% of the width, centred, on solid #F6F2EA,
// opaque sRGB. Used for the 16 and 48 px frames of /favicon.ico (the 32 px frame is
// images/favicon-32.png itself). Usage: swift render-favicon.swift <icon-symbol.pdf> <out.png> <size>
import Foundation
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers

let a = CommandLine.arguments
let page = CGPDFDocument(URL(fileURLWithPath: a[1]) as CFURL)!.page(at: 1)!
let size = Int(a[3])!
let box = page.getBoxRect(.mediaBox)
let s = CGFloat(size) * 0.84 / box.width
let origin = CGPoint(x: (CGFloat(size) - box.width * s) / 2, y: (CGFloat(size) - box.height * s) / 2)
var px = [UInt8](repeating: 255, count: size * size)
let m = CGContext(data: &px, width: size, height: size, bitsPerComponent: 8, bytesPerRow: size,
                  space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue)!
m.interpolationQuality = .high
m.translateBy(x: origin.x, y: origin.y); m.scaleBy(x: s, y: s); m.drawPDFPage(page)
let bg = [0xF6, 0xF2, 0xEA], ink = [0x49, 0x39, 0x2F]
var out = [UInt8](repeating: 255, count: size * size * 4)
for i in 0..<(size * size) {
    let c = 255 - Int(px[i])
    for k in 0..<3 { out[i*4+k] = UInt8((ink[k] * c + bg[k] * (255 - c) + 127) / 255) }
}
let ctx = CGContext(data: &out, width: size, height: size, bitsPerComponent: 8, bytesPerRow: size * 4,
                    space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
let d = CGImageDestinationCreateWithURL(URL(fileURLWithPath: a[2]) as CFURL, UTType.png.identifier as CFString, 1, nil)!
CGImageDestinationAddImage(d, ctx.makeImage()!, nil); CGImageDestinationFinalize(d)
print("wrote \(a[2]) \(size)px")
