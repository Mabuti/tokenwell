import SwiftUI
import HUDCore

@main struct HUDLauncher {
    @MainActor static func main() {
        if CommandLine.arguments.contains("--self-test") {
            exit(Int32(HUDApp.runSelfTest()))
        }
        HUDApp.main()
    }
}
