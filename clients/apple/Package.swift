// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "ResearchHubApple",
    defaultLocalization: "zh-Hans",
    platforms: [
        .macOS("26.0"),
        .iOS("26.0"),
    ],
    products: [
        .executable(name: "ResearchHubApp", targets: ["ResearchHubApp"]),
    ],
    targets: [
        .executableTarget(
            name: "ResearchHubApp",
            path: "Sources/ResearchHubApp",
            swiftSettings: [
                .swiftLanguageMode(.v6),
            ]
        ),
    ]
)
