// Renders /images/icon.png: the Idyll symbol alone, appAccent #49392F, on a transparent
// square canvas. Source: the app repo's design/icon-symbol.pdf (the app icon's symbol, already
// cropped to its ink box, with the hook tails thickened slightly so they hold at small sizes).
// The ink box spans the canvas width (1px of air each side) and is centred vertically, so the
// symbol's ink height is 3111/3906 of its width; the site's CSS sizes and aligns it.
//
// Usage: swift render-symbol.swift <app repo>/design/icon-symbol.pdf images/icon.png 256
import Foundation
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers

let a = CommandLine.arguments
let page = CGPDFDocument(URL(fileURLWithPath: a[1]) as CFURL)!.page(at: 1)!
let size = Int(a[3])!
let box = page.getBoxRect(.mediaBox)
let s = (CGFloat(size) - 2) / box.width
let drawn = CGSize(width: box.width * s, height: box.height * s)
let origin = CGPoint(x: (CGFloat(size) - drawn.width) / 2, y: (CGFloat(size) - drawn.height) / 2)

// Coverage mask: draw the black vector on white, invert so ink = 255.
var px = [UInt8](repeating: 255, count: size * size)
let m = CGContext(data: &px, width: size, height: size, bitsPerComponent: 8, bytesPerRow: size,
                  space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue)!
m.translateBy(x: origin.x, y: origin.y); m.scaleBy(x: s, y: s); m.drawPDFPage(page)

// Straight RGBA: colour #49392F everywhere, alpha = coverage. Written premultiplied.
let srgb = CGColorSpace(name: CGColorSpace.sRGB)!
var out = [UInt8](repeating: 0, count: size * size * 4)
for i in 0..<(size * size) {
    let cov = 255 - Int(px[i])
    out[i*4]   = UInt8((0x49 * cov + 127) / 255)
    out[i*4+1] = UInt8((0x39 * cov + 127) / 255)
    out[i*4+2] = UInt8((0x2F * cov + 127) / 255)
    out[i*4+3] = UInt8(cov)
}
let ctx = CGContext(data: &out, width: size, height: size, bitsPerComponent: 8, bytesPerRow: size * 4,
                    space: srgb, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
let dest = CGImageDestinationCreateWithURL(URL(fileURLWithPath: a[2]) as CFURL, UTType.png.identifier as CFString, 1, nil)!
CGImageDestinationAddImage(dest, ctx.makeImage()!, nil)
CGImageDestinationFinalize(dest)
print("wrote \(a[2]) \(size)x\(size), ink \(drawn.width) x \(drawn.height) at \(origin)")
