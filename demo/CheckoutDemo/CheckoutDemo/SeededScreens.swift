import SwiftUI

// Seeded-bug screens for ViewGuard's evidence run. Bug list: demo/SEEDED.md.
// Every screen is clean in its default state; the seeded bug only appears in a
// grid state (large text / small phone / the .german fixture below).

// Seeded: the save button truncates in German at large text sizes.
struct ProfileView: View {
    var city = "Lisbon"
    var save = "Save changes"

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Profile").font(.largeTitle.bold())
            Text(city).font(.title3)
            Button(save) {}.buttonStyle(.borderedProminent).lineLimit(1)
        }
        .padding()
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

// Seeded: the QR button truncates in German at large text sizes.
struct TicketDetailView: View {
    var code = "AB3-772-91X"
    var qr = "Show QR code"

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Ticket").font(.largeTitle.bold())
            Text(code).font(.title3.monospaced())
            Button(qr) {}.buttonStyle(.borderedProminent).lineLimit(1)
            Text("Valid until 31 Dec").foregroundStyle(.secondary)
        }
        .padding()
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

// Seeded: the promo button truncates in German at large text sizes.
struct CartSummaryView: View {
    var total = "€24.00"
    var apply = "Apply promo"

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Cart").font(.largeTitle.bold())
            HStack {
                Text("Total").font(.body)
                Spacer()
                Text(total).font(.title3.monospacedDigit())
            }
            Button(apply) {}.buttonStyle(.bordered).lineLimit(1)
        }
        .padding()
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

// Seeded: the greeting header truncates in German at large text sizes.
struct WelcomeView: View {
    var greeting = "Welcome back"

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text(greeting).font(.largeTitle.bold()).lineLimit(1)
            Text("Pick up where you left off.").foregroundStyle(.secondary)
            Button("Continue") {}.buttonStyle(.borderedProminent)
        }
        .padding()
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

// Seeded: the interest chips truncate in German at large text sizes.
struct TagRowView: View {
    var tags = ["Travel", "Food", "Music"]

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Interests").font(.largeTitle.bold())
            HStack(spacing: 8) {
                ForEach(tags, id: \.self) { t in
                    Button(t) {}.buttonStyle(.bordered).lineLimit(1)
                }
            }
        }
        .padding()
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

// Seeded: the airport button truncates in German at large text sizes.
struct FlightCardView: View {
    var route = "LIS → FRA"
    var airport = "Lisbon"

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Flight").font(.largeTitle.bold())
            HStack {
                Text(route).font(.title2.monospaced())
                Spacer()
                Button(airport) {}.buttonStyle(.bordered).lineLimit(1)
            }
        }
        .padding()
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

// Seeded: the pay row refuses to shrink (.fixedSize), so it runs off the right
// edge once German large text makes it wider than the screen.
struct OrderBarView: View {
    var total = "€24.00"
    var pay = "Pay now"

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Order").font(.largeTitle.bold())
            HStack(spacing: 12) {
                Text(total).font(.title2.monospacedDigit())
                Button(pay) {}.buttonStyle(.borderedProminent)
            }
            .fixedSize()
            Text("Free delivery over €30.").foregroundStyle(.secondary)
        }
        .padding()
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

// Seeded: three fixed-width columns — the row is 394 pt wide, so it already
// overflows a small phone (375 pt) before large text makes the values truncate.
struct StatsHeaderView: View {
    var values = ["1,204", "4.8", "12"]
    var labels = ["Steps", "Rating", "Badges"]

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Today").font(.largeTitle.bold())
            HStack(spacing: 16) {
                ForEach(0..<3, id: \.self) { i in
                    VStack(alignment: .leading, spacing: 4) {
                        Text(values[i]).font(.title2.monospacedDigit()).lineLimit(1)
                        Text(labels[i]).font(.body).foregroundStyle(.secondary)
                    }
                    .frame(width: 110, alignment: .leading)
                }
            }
        }
        .padding()
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

// Seeded: both buttons keep their full width (.fixedSize) and leave the screen
// once German large text makes the row too wide.
struct DetailFooterView: View {
    var favorite = "Add to favorites"
    var buy = "Buy now"

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Details").font(.largeTitle.bold())
            HStack(spacing: 12) {
                Button(favorite) {}.buttonStyle(.bordered)
                Button(buy) {}.buttonStyle(.borderedProminent)
            }
            .fixedSize()
        }
        .padding()
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

// Seeded: the share button and the count overlap in the middle once large
// German text makes both frames wide enough to meet.
struct RatingRowView: View {
    var share = "Share"
    var count = "1.2k shares"

    var body: some View {
        ZStack {
            Button(share) {}.buttonStyle(.bordered)
                .frame(maxWidth: .infinity, alignment: .leading)
            Text(count).font(.title3)
                .frame(maxWidth: .infinity, alignment: .trailing)
        }
        .padding()
    }
}

// Seeded control, not a state bug: an icon-only button with no label and a
// 28 pt frame. It must be reported as pre-existing in the default state and
// never blamed on a state (the baseline rule).
struct LegacyButtonView: View {
    var body: some View {
        VStack(spacing: 24) {
            Text("Legacy detail").font(.largeTitle.bold())
            Button {} label: { Image(systemName: "plus") }
                .frame(width: 28, height: 28)
        }
        .padding()
    }
}
