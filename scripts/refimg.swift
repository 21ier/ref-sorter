// refimg: tiny ImageIO helper for refsort (macOS built-in frameworks only).
//   refimg info    <in>                   -> JSON {w,h,alpha,orientation,type,frames}  (w/h already oriented)
//   refimg convert <in> <out.png|jpg> <maxdim> -> oriented, resized, metadata-free copy; prints JSON {w,h}
//   refimg pixels  <in> <out.raw> <size>  -> size*size RGBA8 (sRGB, premultiplied) for colour analysis
//   refimg ocr     <in>                   -> JSON {text, lines}: on-device text recognition (Korean + English)
//   refimg frame   <video> <frame.jpg> <poster.jpg> -> a representative frame (10% in, at most 3 s) and the same
//                  frame with a play badge; prints JSON {w,h,duration}
import AVFoundation
import CoreGraphics
import Foundation
import ImageIO
import UniformTypeIdentifiers
import Vision

func fail(_ msg: String) -> Never {
    FileHandle.standardError.write((msg + "\n").data(using: .utf8)!)
    exit(1)
}

let args = CommandLine.arguments
guard args.count >= 3 else { fail("usage: refimg info|convert|pixels <in> [out] [n]") }
let cmd = args[1]

func writeJPEG(_ img: CGImage, _ path: String) {
    let url = URL(fileURLWithPath: path)
    guard let dst = CGImageDestinationCreateWithURL(url as CFURL, UTType.jpeg.identifier as CFString, 1, nil) else {
        fail("cannot write \(path)")
    }
    CGImageDestinationAddImage(dst, img, [kCGImageDestinationLossyCompressionQuality: 0.9] as CFDictionary)
    guard CGImageDestinationFinalize(dst) else { fail("write failed") }
}

if cmd == "frame" {
    guard args.count >= 5 else { fail("usage: refimg frame <video> <frame.jpg> <poster.jpg>") }
    let asset = AVURLAsset(url: URL(fileURLWithPath: args[2]))
    guard !asset.tracks(withMediaType: .video).isEmpty else { fail("no video track: \(args[2])") }
    let duration = CMTimeGetSeconds(asset.duration)
    let gen = AVAssetImageGenerator(asset: asset)
    gen.appliesPreferredTrackTransform = true
    gen.maximumSize = CGSize(width: 2560, height: 2560)
    let at = duration.isFinite && duration > 0 ? min(duration * 0.1, 3.0) : 0
    let frame: CGImage
    do { frame = try gen.copyCGImage(at: CMTime(seconds: at, preferredTimescale: 600), actualTime: nil) }
    catch { fail("cannot read a frame: \(error)") }
    writeJPEG(frame, args[3])
    let w = frame.width, h = frame.height
    guard let cs = CGColorSpace(name: CGColorSpace.sRGB),
          let ctx = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0, space: cs,
                              bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { fail("context failed") }
    ctx.draw(frame, in: CGRect(x: 0, y: 0, width: w, height: h))
    let r = Double(min(w, h)) * 0.12, cx = Double(w) / 2, cy = Double(h) / 2
    ctx.setFillColor(CGColor(srgbRed: 0, green: 0, blue: 0, alpha: 0.45))
    ctx.fillEllipse(in: CGRect(x: cx - r, y: cy - r, width: 2 * r, height: 2 * r))
    ctx.setStrokeColor(CGColor(srgbRed: 1, green: 1, blue: 1, alpha: 0.9))
    ctx.setLineWidth(max(2, r * 0.07))
    ctx.strokeEllipse(in: CGRect(x: cx - r, y: cy - r, width: 2 * r, height: 2 * r))
    ctx.setFillColor(CGColor(srgbRed: 1, green: 1, blue: 1, alpha: 0.95))
    ctx.move(to: CGPoint(x: cx - r * 0.32, y: cy - r * 0.48))
    ctx.addLine(to: CGPoint(x: cx - r * 0.32, y: cy + r * 0.48))
    ctx.addLine(to: CGPoint(x: cx + r * 0.52, y: cy))
    ctx.closePath()
    ctx.fillPath()
    guard let badged = ctx.makeImage() else { fail("draw failed") }
    writeJPEG(badged, args[4])
    print("{\"w\":\(w),\"h\":\(h),\"duration\":\(duration.isFinite ? duration : 0)}")
    exit(0)
}

guard let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: args[2]) as CFURL, nil),
      CGImageSourceGetCount(src) > 0 else { fail("cannot read image: \(args[2])") }
let props = CGImageSourceCopyPropertiesAtIndex(src, 0, nil) as? [CFString: Any] ?? [:]
var pw = (props[kCGImagePropertyPixelWidth] as? Int) ?? 0
var ph = (props[kCGImagePropertyPixelHeight] as? Int) ?? 0
let orientation = (props[kCGImagePropertyOrientation] as? Int) ?? 1
if (5...8).contains(orientation) { swap(&pw, &ph) }
let hasAlpha = (props[kCGImagePropertyHasAlpha] as? Bool) ?? false
let srcType = (CGImageSourceGetType(src) as String?) ?? "unknown"

func render(maxDim: Int) -> CGImage {
    let opts: [CFString: Any] = [
        kCGImageSourceCreateThumbnailFromImageAlways: true,
        kCGImageSourceCreateThumbnailWithTransform: true,
        kCGImageSourceThumbnailMaxPixelSize: max(1, maxDim),
        kCGImageSourceShouldCacheImmediately: true,
    ]
    guard let img = CGImageSourceCreateThumbnailAtIndex(src, 0, opts as CFDictionary) else { fail("decode failed") }
    return img
}

switch cmd {
case "info":
    print("{\"w\":\(pw),\"h\":\(ph),\"alpha\":\(hasAlpha),\"orientation\":\(orientation),\"type\":\"\(srcType)\",\"frames\":\(CGImageSourceGetCount(src))}")
case "convert":
    guard args.count >= 5 else { fail("usage: refimg convert <in> <out> <maxdim>") }
    let out = URL(fileURLWithPath: args[3])
    let maxDim = min(Int(args[4]) ?? 4096, max(pw, ph))
    let img = render(maxDim: maxDim)
    let isJPEG = ["jpg", "jpeg"].contains(out.pathExtension.lowercased())
    let type = (isJPEG ? UTType.jpeg : UTType.png).identifier as CFString
    guard let dst = CGImageDestinationCreateWithURL(out as CFURL, type, 1, nil) else { fail("cannot write \(out.path)") }
    let dprops: [CFString: Any] = isJPEG ? [kCGImageDestinationLossyCompressionQuality: 0.9] : [:]
    CGImageDestinationAddImage(dst, img, dprops as CFDictionary)
    guard CGImageDestinationFinalize(dst) else { fail("write failed") }
    print("{\"w\":\(img.width),\"h\":\(img.height)}")
case "pixels":
    guard args.count >= 5 else { fail("usage: refimg pixels <in> <out.raw> <size>") }
    let size = max(4, Int(args[4]) ?? 48)
    let img = render(maxDim: size * 4)
    guard let cs = CGColorSpace(name: CGColorSpace.sRGB),
          let ctx = CGContext(data: nil, width: size, height: size, bitsPerComponent: 8, bytesPerRow: size * 4,
                              space: cs, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)
    else { fail("context failed") }
    ctx.interpolationQuality = .medium
    ctx.draw(img, in: CGRect(x: 0, y: 0, width: size, height: size))
    guard let raw = ctx.data else { fail("no pixel data") }
    do { try Data(bytes: raw, count: size * size * 4).write(to: URL(fileURLWithPath: args[3])) } catch { fail("\(error)") }
case "ocr":
    let img = render(maxDim: min(max(pw, ph), 3000))
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.usesLanguageCorrection = true
    req.recognitionLanguages = ["ko-KR", "en-US"]
    do { try VNImageRequestHandler(cgImage: img, options: [:]).perform([req]) } catch { fail("ocr failed: \(error)") }
    // top-to-bottom, then left-to-right (Vision's origin is bottom-left)
    let obs = (req.results ?? []).sorted {
        abs($0.boundingBox.midY - $1.boundingBox.midY) > 0.01 ? $0.boundingBox.midY > $1.boundingBox.midY
                                                               : $0.boundingBox.minX < $1.boundingBox.minX
    }
    let lines = obs.compactMap { $0.topCandidates(1).first?.string }
    let json = try! JSONSerialization.data(withJSONObject: ["text": lines.joined(separator: "\n"), "lines": lines.count])
    print(String(data: json, encoding: .utf8)!)
default:
    fail("unknown command \(cmd)")
}
