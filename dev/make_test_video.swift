// 시험용 영상 만들기: swiftc -O -o make_test_video dev/make_test_video.swift && ./make_test_video out.mp4 [초]
// 3초짜리 640x360 H.264 영상(배경색이 바뀌고 노란 원이 지나감)을 만든다. 영상 레퍼런스 처리를 시험할 때 쓴다.
import AVFoundation
import CoreGraphics

let args = CommandLine.arguments
guard args.count >= 2 else { print("usage: make_test_video <out.mp4> [seconds]"); exit(1) }
let out = URL(fileURLWithPath: args[1])
try? FileManager.default.removeItem(at: out)
let w = 640, h = 360, fps: Int32 = 10, seconds = Int(args.count > 2 ? args[2] : "3") ?? 3
let writer = try! AVAssetWriter(outputURL: out, fileType: .mp4)
let input = AVAssetWriterInput(mediaType: .video, outputSettings: [
    AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: w, AVVideoHeightKey: h])
let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes: [
    kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32ARGB,
    kCVPixelBufferWidthKey as String: w, kCVPixelBufferHeightKey as String: h])
writer.add(input)
writer.startWriting()
writer.startSession(atSourceTime: .zero)
let frames = Int(fps) * seconds
for i in 0..<frames {
    while !input.isReadyForMoreMediaData { usleep(1000) }
    var pb: CVPixelBuffer?
    CVPixelBufferPoolCreatePixelBuffer(nil, adaptor.pixelBufferPool!, &pb)
    CVPixelBufferLockBaseAddress(pb!, [])
    let ctx = CGContext(data: CVPixelBufferGetBaseAddress(pb!), width: w, height: h, bitsPerComponent: 8,
                        bytesPerRow: CVPixelBufferGetBytesPerRow(pb!), space: CGColorSpaceCreateDeviceRGB(),
                        bitmapInfo: CGImageAlphaInfo.noneSkipFirst.rawValue)!
    let t = Double(i) / Double(frames)
    ctx.setFillColor(CGColor(red: 0.12 + 0.45 * t, green: 0.25, blue: 0.62, alpha: 1))
    ctx.fill(CGRect(x: 0, y: 0, width: w, height: h))
    ctx.setFillColor(CGColor(red: 1, green: 0.84, blue: 0.2, alpha: 1))
    ctx.fillEllipse(in: CGRect(x: 40 + 460 * t, y: 120, width: 120, height: 120))
    CVPixelBufferUnlockBaseAddress(pb!, [])
    adaptor.append(pb!, withPresentationTime: CMTime(value: Int64(i), timescale: fps))
}
input.markAsFinished()
let done = DispatchSemaphore(value: 0)
writer.finishWriting { done.signal() }
done.wait()
print(writer.status == .completed ? "ok \(out.path)" : "failed \(String(describing: writer.error))")
