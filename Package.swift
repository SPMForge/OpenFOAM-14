// swift-tools-version: 5.9

import PackageDescription

let package = Package(
    name: "OpenFOAM-14",
    platforms: [
        .iOS("15.0"),
        .macOS("12.0"),
        .macCatalyst("15.0"),
        .tvOS("15.0"),
        .watchOS("9.0"),
        .visionOS("1.0")
    ],
    products: [
        .library(name: "OpenFOAM", targets: ["OpenFOAM"])
    ],
    targets: [
        .binaryTarget(
            name: "OpenFOAM",
            url: "https://github.com/SPMForge/OpenFOAM-14/releases/download/14.0.20261008-alpha.4/OpenFOAM-14-20261008-apple.xcframework.zip",
            checksum: "41003bfc1c7a8f63b7056de2ee08dd9621175f4c52b5cef6592509e92f1d804c"
        )
    ]
)
