import XCTest

/// Saves the pictures the visual references in `spec/ui` are compared with.
extension XCTestCase {
    /// Runs the steps of a scenario with the device in light or dark mode.
    @MainActor
    func inMode(_ mode: XCUIDevice.Appearance, _ steps: () throws -> Void) rethrows {
        XCUIDevice.shared.appearance = mode
        defer { XCUIDevice.shared.appearance = .light }
        try steps()
    }

    /// Saves what the app shows now as `<reference>.png`, without the status bar.
    @MainActor
    func capture(_ reference: String) throws {
        let folder = try XCTUnwrap(
            ProcessInfo.processInfo.environment["CAPTURES_DIR"], "run the tests with ./run-tests.sh")
        let screen = try stillScreen()
        let pixels = try XCTUnwrap(screen.cgImage)
        let bar = XCUIApplication(bundleIdentifier: "com.apple.springboard").statusBars.firstMatch
        let top = bar.exists ? Int((bar.frame.maxY * screen.scale).rounded()) : 0
        let app = CGRect(x: 0, y: top, width: pixels.width, height: pixels.height - top)
        let picture = try XCTUnwrap(pixels.cropping(to: app).flatMap { UIImage(cgImage: $0).pngData() })
        try picture.write(to: URL(fileURLWithPath: folder).appendingPathComponent(reference + ".png"))
    }

    /// The screen once it has stopped moving: two pictures in a row are the same.
    @MainActor
    private func stillScreen() throws -> UIImage {
        var last = XCUIScreen.main.screenshot()
        for _ in 0..<20 {
            RunLoop.current.run(until: Date().addingTimeInterval(0.25))
            let next = XCUIScreen.main.screenshot()
            if next.pngRepresentation == last.pngRepresentation { return next.image }
            last = next
        }
        throw NeverStill()
    }
}

private struct NeverStill: Error, CustomStringConvertible {
    let description = "the screen never stopped moving"
}
