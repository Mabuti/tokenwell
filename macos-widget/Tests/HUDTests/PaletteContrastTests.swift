import SwiftUI
import AppKit
import XCTest
@testable import HUDCore

final class PaletteContrastTests: XCTestCase {
    private func luminance(_ color: Color) -> Double {
        let c = NSColor(color).usingColorSpace(.sRGB)!
        func channel(_ x: CGFloat) -> Double {
            let v = Double(x)
            return v <= 0.04045 ? v / 12.92 : pow((v + 0.055) / 1.055, 2.4)
        }
        return 0.2126 * channel(c.redComponent) + 0.7152 * channel(c.greenComponent)
            + 0.0722 * channel(c.blueComponent)
    }

    private func ratio(_ a: Color, _ b: Color) -> Double {
        let values = [luminance(a), luminance(b)].sorted(by: >)
        return (values[0] + 0.05) / (values[1] + 0.05)
    }

    func testRequiredPaletteContrastPairs() {
        for theme in [DockTheme.dark, .light] {
            let p = DockPalette.resolve(theme: theme, transparency: .medium,
                                        systemIsDark: theme == .dark)
            let panel = p.panel
            for (name, color) in [("text", p.text), ("dim", p.textDim),
                                  ("accent", p.accent), ("good", p.good), ("bad", p.bad)] {
                XCTAssertGreaterThanOrEqual(ratio(color, p.base), 4.5, "\(theme.label) \(name) on bg")
                XCTAssertGreaterThanOrEqual(ratio(color, panel), 4.5, "\(theme.label) \(name) on panel")
            }
            let ink = theme == .dark ? Color(hex: 0x0A0D12) : .white
            XCTAssertGreaterThanOrEqual(ratio(ink, p.isDark ? Palette.warn : Color(hex: 0xA76000)), 4.5)
            XCTAssertGreaterThanOrEqual(ratio(p.second, p.base), 3)
            XCTAssertGreaterThanOrEqual(ratio(p.second, panel), 3)
            XCTAssertGreaterThanOrEqual(ratio(p.controlBorder, p.base), 3)
            XCTAssertGreaterThanOrEqual(ratio(p.controlBorder, panel), 3)
            XCTAssertGreaterThanOrEqual(ratio(p.panelBorder, p.base), 1.3)
            XCTAssertGreaterThanOrEqual(ratio(p.panelBorder, panel), 1.3)
            XCTAssertGreaterThanOrEqual(ratio(p.text, p.panel2), 4.5,
                                         "\(theme.label) panel2 label and credits banner text")
            if theme == .light {
                XCTAssertLessThan(ratio(p.accent, p.panel2), 4.5,
                                  "light accent on panel2 needs the readable text treatment")
            } else {
                XCTAssertGreaterThanOrEqual(ratio(p.accent, p.panel2), 4.5,
                                            "dark accent on panel2")
            }
        }
    }
}
