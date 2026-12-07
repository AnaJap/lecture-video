// Face landmarks + subject cut-out with Apple's Vision framework (built into macOS, nothing to download).
// usage: swift vision.swift IMAGE OUT_MASK.png OUT_LANDMARKS.json
import Foundation
import Vision
import CoreImage
import ImageIO
import UniformTypeIdentifiers

let args = CommandLine.arguments
let url = URL(fileURLWithPath: args[1])
guard let src = CGImageSourceCreateWithURL(url as CFURL, nil),
      let cg = CGImageSourceCreateImageAtIndex(src, 0, nil) else { fatalError("cannot read image") }
let W = cg.width, H = cg.height
let handler = VNImageRequestHandler(cgImage: cg, options: [:])
let faceReq = VNDetectFaceLandmarksRequest()
let maskReq = VNGenerateForegroundInstanceMaskRequest()
try handler.perform([faceReq, maskReq])

var out: [String: Any] = ["width": W, "height": H]
if let face = faceReq.results?.first, let lm = face.landmarks {
    let size = CGSize(width: W, height: H)
    func pts(_ r: VNFaceLandmarkRegion2D?) -> [[Double]] {
        guard let r = r else { return [] }
        return r.pointsInImage(imageSize: size).map { [Double($0.x), Double(H) - Double($0.y)] }
    }
    out["landmarks"] = ["leftEye": pts(lm.leftEye), "rightEye": pts(lm.rightEye),
                        "leftEyebrow": pts(lm.leftEyebrow), "rightEyebrow": pts(lm.rightEyebrow),
                        "leftPupil": pts(lm.leftPupil), "rightPupil": pts(lm.rightPupil),
                        "nose": pts(lm.nose), "noseCrest": pts(lm.noseCrest), "medianLine": pts(lm.medianLine),
                        "outerLips": pts(lm.outerLips), "innerLips": pts(lm.innerLips), "faceContour": pts(lm.faceContour)]
    let b = face.boundingBox
    out["face"] = [Double(b.minX) * Double(W), Double(H) - Double(b.maxY) * Double(H), Double(b.width) * Double(W), Double(b.height) * Double(H)]
    out["roll"] = face.roll?.doubleValue ?? 0
    out["yaw"] = face.yaw?.doubleValue ?? 0
} else {
    out["landmarks"] = NSNull()
}
if let obs = maskReq.results?.first {
    let buf = try obs.generateScaledMaskForImage(forInstances: obs.allInstances, from: handler)
    let ci = CIImage(cvPixelBuffer: buf)
    let ctx = CIContext()
    if let mcg = ctx.createCGImage(ci, from: ci.extent, format: .L8, colorSpace: CGColorSpaceCreateDeviceGray()),
       let dest = CGImageDestinationCreateWithURL(URL(fileURLWithPath: args[2]) as CFURL, UTType.png.identifier as CFString, 1, nil) {
        CGImageDestinationAddImage(dest, mcg, nil)
        CGImageDestinationFinalize(dest)
        out["mask"] = args[2]
    }
}
let data = try JSONSerialization.data(withJSONObject: out, options: [.prettyPrinted])
try data.write(to: URL(fileURLWithPath: args[3]))
print("ok", W, H, (out["landmarks"] is NSNull) ? "no face found" : "face found")
