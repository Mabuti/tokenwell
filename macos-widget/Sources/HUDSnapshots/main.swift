import Foundation
import HUDCore

@main struct HUDSnapshots {
    @MainActor static func main() throws {
        guard CommandLine.arguments.count == 2 else {
            fputs("usage: HUDSnapshots <output-directory>\n", stderr)
            exit(2)
        }
        try HUDSnapshotRendering.render(to: URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true))
    }
}
