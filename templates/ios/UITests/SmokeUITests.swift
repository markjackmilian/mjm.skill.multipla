import XCTest

final class SmokeUITests: XCTestCase {
    @MainActor
    func test_SC001_appLaunches() {
        let app = XCUIApplication()
        app.launchArguments = ["-resetState"]
        app.launch()

        let root = app.descendants(matching: .any)["app.root"].firstMatch
        XCTAssertTrue(root.waitForExistence(timeout: 10))
    }
}
