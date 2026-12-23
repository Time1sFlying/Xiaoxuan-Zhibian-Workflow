// macOS only. Read one local image from standard input. Return tentative text, never fetch a URL.
import Foundation
import Vision
import ImageIO

struct Fragment: Encodable {
    let text: String
    let confidence: Float
    let top: CGFloat
    let left: CGFloat
}

func recognize(_ data: Data) throws -> [Fragment] {
    guard data.count <= 15_000_000,
          let source = CGImageSourceCreateWithData(data as CFData, nil),
          let props = CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [String:Any],
          let width = props[kCGImagePropertyPixelWidth as String] as? Int,
          let height = props[kCGImagePropertyPixelHeight as String] as? Int,
          (8...25000).contains(width), (8...25000).contains(height),
          width * height <= 32_000_000,
          let frame = CGImageSourceCreateImageAtIndex(source, 0, nil)
    else { throw NSError(domain: "invalid image or dimensions", code: 1) }
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = true
    request.recognitionLanguages = ["zh-Hans", "en-US"]
    try VNImageRequestHandler(cgImage: frame).perform([request])
    return (request.results ?? []).compactMap {
        guard let match = $0.topCandidates(1).first else { return nil }
        return Fragment(text: match.string, confidence: match.confidence, top: 1 - $0.boundingBox.maxY, left: $0.boundingBox.minX)
    }
}

do {
    let data = FileHandle.standardInput.readDataToEndOfFile()
    let lines = try recognize(data)
    FileHandle.standardOutput.write(try JSONEncoder().encode(lines))
} catch {
    fputs("无法在本机识别这张图，请人工查看原文。\n", stderr)
    exit(1)
}
