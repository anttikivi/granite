#!/usr/bin/env xcrun swift

// SPDX-FileCopyrightText: © 2026 Antti Kivi <antti@anttikivi.com>
//
// SPDX-License-Identifier: GPL-3.0-or-later

import AppKit
import Foundation

struct Input: Decodable {
    let name: String
    let output: String
    let colors: [String: RGB]
}

struct RGB: Decodable {
    let r: Double
    let g: Double
    let b: Double
}

func terminalColor(_ rgb: RGB) throws -> Data {
    let color = NSColor(
        srgbRed: CGFloat(rgb.r),
        green: CGFloat(rgb.g),
        blue: CGFloat(rgb.b),
        alpha: 1
    )

    return try NSKeyedArchiver.archivedData(
        withRootObject: color,
        requiringSecureCoding: false
    )
}

let inputData = FileHandle.standardInput.readDataToEndOfFile()
let input = try JSONDecoder().decode(Input.self, from: inputData)

var profile: [String: Any] = [
    "name": input.name,
    "type": "Window Settings",
    "ProfileCurrentVersion": 2.04,
    "columnCount": 90,
    "rowCount": 50,
]

for (key, rgb) in input.colors {
    profile[key] = try terminalColor(rgb)
}

let plist = try PropertyListSerialization.data(
    fromPropertyList: profile,
    format: .xml,
    options: 0
)

try plist.write(to: URL(fileURLWithPath: input.output), options: .atomic)
