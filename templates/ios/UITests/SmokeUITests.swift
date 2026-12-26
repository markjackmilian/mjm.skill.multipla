import XCTest

final class SmokeUITests: XCTestCase {
    @MainActor
    func test_SC001_appLaunches() {
        let app = XCUIApplication()
        app.launchArguments = ["-resetState"]
        app.launch()

        XCTAssertTrue(app.staticTexts["app.root"].waitForExistence(timeout: 10))
    }
}
