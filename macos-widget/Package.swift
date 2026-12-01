// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "HUD",
    platforms: [.macOS(.v13)],
    products: [.executable(name: "HUD", targets: ["HUD"]),
               .executable(name: "HUDSnapshots", targets: ["HUDSnapshots"])],
    targets: [
        .target(name: "HUDCore", path: "Sources/HUD",
                resources: [.copy("Resources/Fonts")]),
        .executableTarget(name: "HUD", dependencies: ["HUDCore"],
                          path: "Sources/HUDLauncher"),
        .executableTarget(name: "HUDSnapshots", dependencies: ["HUDCore"],
                          path: "Sources/HUDSnapshots"),
        // Pure logic only (edge snapping geometry): `swift test` needs no
        // screen, no daemon and no Accessibility permission.
        .testTarget(name: "HUDTests", dependencies: ["HUDCore"],
                    path: "Tests/HUDTests"),
    ]
)
