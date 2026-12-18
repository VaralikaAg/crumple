import Vision
import AppKit

// args: png, canvasWidth, canvasHeight, then label|x|y|w|h in points.
// Prints one JSON object per line: {"want":..., "saw":..., "ms":...}.
let args = CommandLine.arguments
guard args.count >= 4,
      let img = NSImage(contentsOfFile: args[1])?.cgImage(forProposedRect: nil, context: nil, hints: nil),
      let canvasW = Double(args[2]), canvasW > 0 else {
    FileHandle.standardError.write(Data("usage: ocr <png> <canvasW> <canvasH> <label|x|y|w|h>...\n".utf8))
    exit(2)
}
let scale = Double(img.width) / canvasW
let pad = 8.0 * scale

func json(_ s: String) -> String {
    let data = try! JSONSerialization.data(withJSONObject: [s], options: [])
    return String(decoding: data, as: UTF8.self).dropFirst().dropLast().description
}

for a in args.dropFirst(4) {
    let p = a.split(separator: "|", maxSplits: 5).map(String.init)
    guard p.count == 5, let x = Double(p[1]), let y = Double(p[2]),
          let w = Double(p[3]), let h = Double(p[4]) else { continue }
    let rect = CGRect(x: x * scale - pad, y: y * scale - pad,
                      width: w * scale + pad * 2, height: h * scale + pad * 2)
        .intersection(CGRect(x: 0, y: 0, width: img.width, height: img.height))
    let t = Date()
    var saw = ""
    if !rect.isNull, rect.width > 1, rect.height > 1, let c = img.cropping(to: rect) {
        let r = VNRecognizeTextRequest()
        r.recognitionLevel = .accurate
        r.usesLanguageCorrection = false
        try? VNImageRequestHandler(cgImage: c).perform([r])
        saw = (r.results ?? []).compactMap { $0.topCandidates(1).first?.string }.joined(separator: " ")
    }
    let ms = Int(Date().timeIntervalSince(t) * 1000)
    print("{\"want\":\(json(p[0])),\"saw\":\(json(saw)),\"ms\":\(ms)}")
}
