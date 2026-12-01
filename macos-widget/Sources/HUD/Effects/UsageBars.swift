import SwiftUI

/// The two places the card draws "this much of the window is used".
///
/// Both are the same idea at different sizes: a track, and a fill that reaches
/// as far as the percentage printed beside it. The effect replaces the flat
/// fill with a liquid one that flows toward a new value instead of jumping to
/// it; the fallbacks are the rectangles that were there before.
///
/// Neither takes a percentage straight from the API: `UsageFill.width` holds
/// the clamping rules (over 100 never overflows, a non-zero percentage keeps a
/// visible sliver, an unknown percentage fills the bar) and stays the single
/// definition of how far a fill reaches — the effect gets the same number as a
/// 0...1 fraction of the width it was given.
///
/// Two things about the effect are the same at both sizes:
///
/// - It draws its own full-width bar, background included, and reaches
///   `fraction` by itself. So it is never framed to the fill width — that would
///   scale the bar down and then fill a fraction OF a fraction.
/// - That background is opaque black, and these bars sit on a translucent card.
///   `.screen` is what removes it: black contributes nothing, and the liquid
///   adds light over whatever track is underneath.
///
/// That last point is also why both bars take the card's `DockPalette` and fall
/// back to the plain fill on a LIGHT one. `.screen` only ever adds light, and
/// adding light to a white card gives white: the liquid would be invisible and
/// the percentage unreadable. The plain rectangles have no such problem, so a
/// light card gets those and a dark card keeps the effect.

/// The session block's background — the whole "recently used" panel doubles as
/// a progress bar, so a recently used account at 61% is 61% filled rather than a slab.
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

    private var tint: Color { color ?? palette.usage(percent, threshold: threshold) }

}
