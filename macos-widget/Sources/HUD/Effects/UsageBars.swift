import SwiftUI

/// Compact session status block used behind the session information.

/// The session block background.
struct SessionFillBar: View {
    let percent: Double?
    /// Every recently used account's block is filled; several can be true during
    /// the 15-minute grace window, while the others show the track.
    let serving: Bool
    /// The card's resolved colours, for the track and for whether the liquid
    /// fill can run at all — see the note above about `.screen`.
    let palette: DockPalette
    var cornerRadius: CGFloat = 4

    var body: some View {
        RoundedRectangle(cornerRadius: cornerRadius).fill(palette.panel2)
    }
}

/// One terminal-style meter under each usage window.
struct MeterBar: View {
    let percent: Double?
    /// The account's own switch threshold, so the colour changes where rotation
    /// actually happens rather than at an arbitrary band.
    let threshold: Double?
    /// The card's resolved colours — see `SessionFillBar`.
    let palette: DockPalette
    /// The colour of the figure printed above this meter. When given, the bar
    /// uses it, so a weekly 92% cannot be a red number over an amber bar.
    var color: Color? = nil

    var body: some View {
        Text("[\(bar)\(String(repeating: ".", count: 10 - bar.count))] \(percent.map { "\(Int($0.rounded()))%" } ?? "—")")
            .font(HUDTypography.font(size: 9, weight: .bold))
            .foregroundStyle(tint)
            .lineLimit(1).minimumScaleFactor(0.65)
    }

    private var bar: String {
        guard let percent else { return "" }
        return String(repeating: "#", count: min(max(Int(percent / 10), 0), 10))
    }

    private var tint: Color {
        guard palette.isDark else { return palette.text }
        return color ?? palette.usage(percent, threshold: threshold)
    }

}
