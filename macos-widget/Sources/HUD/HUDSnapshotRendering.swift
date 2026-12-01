import SwiftUI
import AppKit

private struct HUDSnapshotSurface: View {
    let mode: String
    let palette: DockPalette
    let profiles: [Profile]

    var body: some View {
        ZStack(alignment: .topLeading) {
            palette.base.ignoresSafeArea()
            if mode == "card" {
                DetailCard(profile: profiles[0], spend: Spend(cost: 4.82, requests: 23, tokens: 48120),
                           updated: Date(timeIntervalSince1970: 1_782_000_000), palette: palette)
                    .padding(12)
            } else {
                let horizontal = mode == "floating-horizontal" || mode == "docked-top"
                let contents = Group {
                    if horizontal {
                        HStack(spacing: 9) { ForEach(profiles) { tile($0) } }
                    } else {
                        VStack(spacing: 10) { ForEach(profiles) { tile($0) } }
                    }
                }
                contents
                    .padding(.horizontal, horizontal ? 10 : 8)
                    .padding(.vertical, horizontal ? 8 : 10)
                    .background(RoundedRectangle(cornerRadius: 4).fill(palette.panel)
                        .overlay(RoundedRectangle(cornerRadius: 4).strokeBorder(palette.panelBorder, lineWidth: 1)))
                    .padding(mode == "docked-right" || mode == "docked-top" ? EdgeInsets(top: 0, leading: 0, bottom: 0, trailing: 0) : EdgeInsets(top: 12, leading: 12, bottom: 12, trailing: 12))
                    .frame(maxWidth: .infinity, maxHeight: .infinity,
                           alignment: mode == "docked-right" ? .trailing : mode == "docked-top" ? .top : .center)
            }
        }
        .frame(width: mode == "card" ? 370 : mode == "floating-horizontal" || mode == "docked-top" ? 430 : 205,
               height: mode == "floating-horizontal" || mode == "docked-top" ? 150 : mode == "card" ? 420 : 430)
    }

    private func tile(_ profile: Profile) -> some View {
        VStack(spacing: 3) {
            ProfileTile(profile: profile, selected: profile.id == "personal", diameter: 46,
                        palette: palette, dockVisible: false)
            Text(Fmt.percent(profile.headlinePercent))
                .font(HUDTypography.font(size: 10, weight: .bold))
                .foregroundStyle(palette.accent)
        }.frame(width: 58)
    }
}

public enum HUDSnapshotRendering {
    @MainActor public static func render(to directory: URL) throws {
        HUDTypography.register()
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        let profiles = try [
            #"{"id":"personal","name":"Max - personal","kind":"oauth","enabled":true,"state":"eligible","plan":"Max","usage_5h_percent":64,"usage_7d_percent":38,"in_use_now":true,"status_word":"healthy"}"#,
            #"{"id":"work","name":"Max - work","kind":"oauth","enabled":true,"state":"eligible","plan":"Team","usage_5h_percent":82,"usage_7d_percent":55,"status_word":"healthy"}"#,
            #"{"id":"shared","name":"Team - shared","kind":"codex","enabled":true,"state":"eligible","plan":"Plus","usage_7d_percent":27,"status_word":"healthy"}"#,
            #"{"id":"codex","name":"Codex - team","kind":"codex","enabled":true,"state":"eligible","plan":"Team","usage_7d_percent":73,"status_word":"healthy"}"#
        ].map { try JSONDecoder().decode(Profile.self, from: Data($0.utf8)) }

        let specs: [(String, String, DockTheme)] = [
            ("floating-vertical", "hud-floating-vertical.png", .dark),
            ("floating-horizontal", "hud-floating-horizontal.png", .dark),
            ("docked-right", "hud-docked-right.png", .dark),
            ("docked-top", "hud-docked-top.png", .dark),
            ("card", "hud-card-dark.png", .dark),
            ("card", "hud-card-light.png", .light)
        ]
        for (mode, filename, theme) in specs {
            let palette = DockPalette.resolve(theme: theme, transparency: .medium, systemIsDark: theme == .dark)
            let renderer = ImageRenderer(content: HUDSnapshotSurface(mode: mode, palette: palette, profiles: profiles))
            renderer.scale = 2
            guard let image = renderer.cgImage,
                  let data = NSBitmapImageRep(cgImage: image).representation(using: .png, properties: [:]) else {
                throw NSError(domain: "HUDSnapshots", code: 1)
            }
            try data.write(to: directory.appendingPathComponent(filename))
        }
    }
}
