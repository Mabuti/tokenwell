import XCTest
@testable import HUDCore

final class SquareTickOrbTests: XCTestCase {
    func testLitTicksUseRoundedShareAndExpectedRingCounts() {
        XCTAssertEqual(SquareTickOrb.litCount(share: 0.64, count: 24), 15)
        XCTAssertEqual(SquareTickOrb.litCount(share: 0.38, count: 16), 6)
        XCTAssertEqual(SquareTickOrb.litCount(share: 0.98, count: 16), 16)
        XCTAssertEqual(SquareTickOrb.litCount(share: 0.5, count: 24), 12)
        XCTAssertEqual(SquareTickOrb.litCount(share: 0.5, count: 16), 8)
        // Swift rounds exact halves away from zero, so these distinguish rounded counts from floor.
        XCTAssertEqual(SquareTickOrb.litCount(share: 12.5 / 24, count: 24), 13)
        XCTAssertEqual(SquareTickOrb.litCount(share: 8.5 / 16, count: 16), 9)
    }

    func testLitTickCountsClampAtBothEnds() {
        XCTAssertEqual(SquareTickOrb.litCount(share: -0.2, count: 24), 0)
        XCTAssertEqual(SquareTickOrb.litCount(share: 1.2, count: 16), 16)
        XCTAssertEqual(SquareTickOrb.litCount(share: .nan, count: 24), 0)
        XCTAssertEqual(SquareTickOrb.litCount(share: 0.5, count: 0), 0)
    }

    func testOrbitIsVisibleOnlyWhileServing() {
        XCTAssertTrue(SquareTickOrb.orbitIsVisible(serving: true))
        XCTAssertFalse(SquareTickOrb.orbitIsVisible(serving: false))
    }

    func testOrbitCompletesOneRevolutionEveryTwoPointSixSeconds() {
        XCTAssertEqual(SquareTickOrb.orbitPeriod, 2.6, accuracy: 1e-9)
        XCTAssertEqual(SquareTickOrb.orbitAngle(at: 0), 0, accuracy: 1e-9)
        XCTAssertEqual(SquareTickOrb.orbitAngle(at: 0.65), .pi / 2, accuracy: 1e-9)
        XCTAssertEqual(SquareTickOrb.orbitAngle(at: 2.6), 0, accuracy: 1e-9)
    }
}
