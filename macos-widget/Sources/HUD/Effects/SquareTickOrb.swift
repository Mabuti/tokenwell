import SwiftUI

/// Two compact usage dials, with a serving indicator orbiting just outside
/// the session dial. Geometry is proportional to the tile so all HUD sizes
/// keep the same visual proportions.
struct SquareTickOrb: View {
    let outerShare: Double
    let innerShare: Double
    let showsInner: Bool
    let outerColor: Color
    let innerColor: Color
    let trackColor: Color
    let orbitColor: Color
    let serving: Bool
    let diameter: CGFloat
    let dockVisible: Bool
    let reduceMotion: Bool

    static let orbitPeriod: Double = 2.6
    static func litCount(share: Double, count: Int) -> Int {
        guard count > 0, share.isFinite else { return 0 }
        let clampedShare = min(max(share, 0), 1)
        return Int((Double(count) * clampedShare).rounded())
    }
    static func orbitIsVisible(serving: Bool) -> Bool { serving }
    static func orbitAngle(at time: Double) -> Double {
        guard time.isFinite else { return 0 }
        let phase = time.truncatingRemainder(dividingBy: orbitPeriod) / orbitPeriod
        return phase * 2 * .pi
    }

    var body: some View {
        ZStack {
            ring(count: 24, share: outerShare, radius: 0.415, tick: 0.052,
                 color: outerColor)
            if showsInner {
                ring(count: 16, share: innerShare, radius: 0.305, tick: 0.044,
                     color: innerColor)
            }
            if Self.orbitIsVisible(serving: serving) {
                orbit
            }
        }
        .frame(width: diameter, height: diameter)
        .accessibilityHidden(true)
    }

    private func ring(count: Int, share: Double, radius: CGFloat, tick: CGFloat,
                      color: Color) -> some View {
        let lit = Self.litCount(share: share, count: count)
        return ZStack {
            ForEach(0..<count, id: \.self) { index in
                let angle = Double(index) / Double(count) * 2 * .pi
                let degrees = angle * 180 / .pi
                let distance = diameter * radius
                RoundedRectangle(cornerRadius: diameter * tick * 0.22)
                    .fill(index < lit ? color : trackColor)
                    .frame(width: diameter * tick, height: diameter * tick)
                    .rotationEffect(.degrees(degrees))
                    .offset(x: CGFloat(sin(angle)) * distance,
                            y: -CGFloat(cos(angle)) * distance)
            }
        }
    }

    @ViewBuilder private var orbit: some View {
        if !reduceMotion && ShaderGate.allowsMotion(
            reduceMotion: false, lowPower: ProcessInfo.processInfo.isLowPowerModeEnabled,
            visible: dockVisible, wanted: serving) {
            TimelineView(.periodic(from: .now, by: ShaderGate.frameInterval)) { context in
                orbitSquare(angle: Self.orbitAngle(at: context.date.timeIntervalSinceReferenceDate))
            }
        } else {
            orbitSquare(angle: 0)
        }
    }

    private func orbitSquare(angle: Double) -> some View {
        let distance = diameter * 0.49
        return RoundedRectangle(cornerRadius: diameter * 0.016)
            .fill(orbitColor)
            .frame(width: diameter * 0.078, height: diameter * 0.078)
            .offset(x: CGFloat(sin(angle)) * distance,
                    y: -CGFloat(cos(angle)) * distance)
    }
}
