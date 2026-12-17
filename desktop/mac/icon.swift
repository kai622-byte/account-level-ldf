import AppKit

// Draw at each native icon size. The white L doubles as the chart's axes.
let output = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)

func render(_ pixels: Int) throws -> Data {
    let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: pixels, pixelsHigh: pixels,
                                  bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
                                  colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    let context = NSGraphicsContext(bitmapImageRep: bitmap)!
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = context
    defer { NSGraphicsContext.restoreGraphicsState() }
    let scale = CGFloat(pixels) / 1024
    context.cgContext.scaleBy(x: scale, y: scale)

    func color(_ red: CGFloat, _ green: CGFloat, _ blue: CGFloat) -> NSColor {
        NSColor(srgbRed: red / 255, green: green / 255, blue: blue / 255, alpha: 1)
    }
    func rounded(_ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat, _ radius: CGFloat) -> NSBezierPath {
        NSBezierPath(roundedRect: NSRect(x: x, y: y, width: w, height: h),
                     xRadius: radius, yRadius: radius)
    }

    let tile = rounded(100, 100, 824, 824, 186)
    context.cgContext.setShadow(offset: CGSize(width: 0, height: -12 * scale), blur: 20 * scale,
                                 color: NSColor.black.withAlphaComponent(0.28).cgColor)
    color(7, 51, 71).setFill()
    tile.fill()
    context.cgContext.setShadow(offset: .zero, blur: 0, color: nil)
    NSGradient(colors: [color(14, 156, 169), color(9, 99, 129), color(6, 47, 79)])!
        .draw(in: tile, angle: -90)
    NSColor.white.withAlphaComponent(0.26).setStroke()
    tile.lineWidth = 5
    tile.stroke()

    let axes = NSBezierPath()
    axes.lineWidth = 88
    axes.lineJoinStyle = .round
    axes.lineCapStyle = .round
    axes.move(to: NSPoint(x: 296, y: 738))
    axes.line(to: NSPoint(x: 296, y: 294))
    axes.line(to: NSPoint(x: 744, y: 294))
    NSColor.white.setStroke()
    axes.stroke()

    let glow = NSGradient(starting: color(45, 204, 182), ending: color(166, 255, 224))!
    for (index, height) in [118, 228, 376].enumerated() {
        let bar = rounded(CGFloat(405 + 142 * index), 397, 92, CGFloat(height), 28)
        glow.draw(in: bar, angle: 90)
    }
    return bitmap.representation(using: .png, properties: [:])!
}

for size in [16, 32, 128, 256, 512] {
    for (scale, suffix) in [(1, ""), (2, "@2x")] {
        let filename = "icon_\(size)x\(size)\(suffix).png"
        try render(size * scale).write(to: output.appendingPathComponent(filename))
    }
}
