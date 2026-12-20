import SwiftUI

// The app entry is a state switcher for manual testing and the demo video:
// the same states ViewGuard renders headlessly, on a real device/simulator.
// CheckoutView.swift itself stays untouched (that is the file ViewGuard fixes).
@main
struct CheckoutDemoApp: App {
    @AppStorage("demoState") private var demoState = "default"

    var body: some Scene {
        WindowGroup {
            VStack(spacing: 0) {
                Picker("State", selection: $demoState) {
                    Text("Default").tag("default")
                    Text("German").tag("german")
                    Text("Long name").tag("long")
                }
                .pickerStyle(.segmented)
                .padding(8)
                checkout
            }
        }
    }

    @ViewBuilder
    private var checkout: some View {
        switch demoState {
        case "german":
            CheckoutView(name: "Maximiliane Freifrau von Hohenstein-Schwarzenberg",
                         cta: "Jetzt kostenpflichtig bestellen")
        case "long":
            CheckoutView(name: "Maximilianiana Alexandra von Habsburg-Lothringen")
        default:
            CheckoutView()
        }
    }
}
