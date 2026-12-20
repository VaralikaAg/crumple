import SwiftUI

// Seeded bug for ViewGuard's Phase 1 demo: the CTA truncates in German at large text sizes.
struct CheckoutView: View {
    var name = "Ana"
    var cta = "Pay now"
    @State private var saveCard = true

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Checkout").font(.largeTitle.bold())
            HStack {
                Text("Deliver to").font(.body)
                Spacer()
                Text(name).font(.body).lineLimit(1)
            }
            Toggle("Save card", isOn: $saveCard)
            HStack(spacing: 8) {
                Button("Cancel") {}.buttonStyle(.bordered).lineLimit(1)
                Button(cta) {}.buttonStyle(.borderedProminent).lineLimit(1)
            }
            .frame(height: 44)
        }
        .padding()
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}
