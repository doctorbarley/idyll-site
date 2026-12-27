// Header and footer screenshots, plus measurements, with WebKit (the engine Safari uses).
// Usage: swift shoot.swift <base-url> <out-dir> <page:name>...   e.g. / :home  /support/:support
// For each page, at 375 and 1280 CSS px wide (device scale 2): <name>-<w>-header.png and
// <name>-<w>-footer.png, and one line per page and width: the symbol image's display, the
// wordmark's box and its vertical offset from the header's centre.
import AppKit
import WebKit

let args = CommandLine.arguments
let base = args[1], outDir = args[2]
let pages = args.dropFirst(3).map { a -> (String, String) in
    let p = a.split(separator: ":", maxSplits: 1).map(String.init); return (p[0], p[1]) }

let measureJS = """
(() => {
  const r = e => { const b = e.getBoundingClientRect(); return [b.x, b.y + scrollY, b.width, b.height]; };
  const head = document.querySelector('.site-head'), foot = document.querySelector('.site-foot');
  const sym = [...document.querySelectorAll('.brand img:not(.wordmark-img)')];
  const wm = document.querySelector('.site-head .wordmark, .site-head .wordmark-img');
  const fwm = document.querySelector('.site-foot .wordmark, .site-foot .wordmark-img');
  const hb = head.getBoundingClientRect(), wb = wm.getBoundingClientRect();
  return JSON.stringify({
    head: r(head), foot: r(foot), docH: document.documentElement.scrollHeight,
    symbols: sym.map(i => getComputedStyle(i).display),
    wordmark: r(wm), footWordmark: r(fwm),
    wordmarkLeftFromBrand: wb.x - wm.closest('.brand').getBoundingClientRect().x,
    centreOffset: (wb.y + wb.height / 2) - (hb.y + hb.height / 2)
  });
})()
"""

final class Shooter: NSObject, WKNavigationDelegate {
    var queue: [(String, String, CGFloat)] = []
    let web: WKWebView
    let window: NSWindow
    override init() {
        web = WKWebView(frame: NSRect(x: 0, y: 0, width: 375, height: 800))
        window = NSWindow(contentRect: web.frame, styleMask: [.borderless], backing: .buffered, defer: false)
        super.init()
        window.contentView = web
        web.navigationDelegate = self
        for (path, name) in pages { for w in [375, 1280] as [CGFloat] { queue.append((path, name, w)) } }
    }
    func next() {
        guard let (path, name, w) = queue.first else { exit(0) }
        web.setFrameSize(NSSize(width: w, height: 900)); window.setContentSize(NSSize(width: w, height: 900))
        var req = URLRequest(url: URL(string: base + path)!)
        req.cachePolicy = .reloadIgnoringLocalAndRemoteCacheData
        web.load(req)
        _ = name
    }
    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        let (_, name, w) = queue.removeFirst()
        // Let fonts and the SVG settle, then size the view to the whole page.
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.0) {
            webView.evaluateJavaScript(measureJS) { res, err in
                guard let json = res as? String, let d = try? JSONSerialization.jsonObject(with: Data(json.utf8)) as? [String: Any] else {
                    print("\(name) \(Int(w)): measure failed \(String(describing: err))"); self.next(); return }
                print("\(name) \(Int(w)): \(json)")
                let docH = (d["docH"] as! NSNumber).doubleValue
                webView.setFrameSize(NSSize(width: w, height: docH)); self.window.setContentSize(NSSize(width: w, height: docH))
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.8) {
                  // Measure again at full height: no scrollbar now, so the layout is the full width.
                  webView.evaluateJavaScript(measureJS) { res2, _ in
                    let d = (res2 as? String).flatMap { try? JSONSerialization.jsonObject(with: Data($0.utf8)) as? [String: Any] } ?? d
                    print("\(name) \(Int(w)) full height: \(res2 as? String ?? "?")")
                    let shots: [(String, [Double])] = [("header", (d["head"] as! [NSNumber]).map(\.doubleValue)),
                                                       ("footer", (d["foot"] as! [NSNumber]).map(\.doubleValue))]
                    var left = shots.count
                    for (part, rr) in shots {
                        let cfg = WKSnapshotConfiguration()
                        cfg.rect = CGRect(x: rr[0], y: rr[1], width: rr[2], height: rr[3])
                        cfg.snapshotWidth = NSNumber(value: rr[2] * 2)
                        webView.takeSnapshot(with: cfg) { img, e in
                            if let img, let tiff = img.tiffRepresentation, let rep = NSBitmapImageRep(data: tiff),
                               let png = rep.representation(using: .png, properties: [:]) {
                                try? png.write(to: URL(fileURLWithPath: "\(outDir)/\(name)-\(Int(w))-\(part).png"))
                            } else { print("snapshot failed \(name) \(part): \(String(describing: e))") }
                            left -= 1; if left == 0 { self.next() }
                        }
                    }
                  }
                }
            }
        }
    }
    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        print("load failed: \(error)"); queue.removeFirst(); next()
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.prohibited)
let s = Shooter()
DispatchQueue.main.async { s.next() }
DispatchQueue.main.asyncAfter(deadline: .now() + 240) { print("timeout"); exit(1) }
app.run()
