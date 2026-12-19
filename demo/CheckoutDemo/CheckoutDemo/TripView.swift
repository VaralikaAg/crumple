import SwiftUI

// A realistic app screen for the landing demo: trip booking summary with a
// header, hero card, info rows, price breakdown and a bottom action bar.
// Seeded bug: destination, total and CTA keep .lineLimit(1), so they truncate
// in German at large text sizes.
struct TripView: View {
    var destination = "Lisbon"
    var dates = "12 – 18 May"
    var travelers = "2 travelers"
    var total = "€1,248.00"
    var cta = "Confirm booking"

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack {
                Image(systemName: "chevron.left").font(.body.weight(.semibold))
                Spacer()
                Text("Trip details").font(.headline)
                Spacer()
                Image(systemName: "square.and.arrow.up").font(.body.weight(.semibold))
            }
            .padding(.horizontal, 20)
            .padding(.vertical, 12)

            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    ZStack(alignment: .bottomLeading) {
                        RoundedRectangle(cornerRadius: 20)
                            .fill(LinearGradient(colors: [.blue.opacity(0.9), .indigo.opacity(0.95)],
                                                 startPoint: .topLeading, endPoint: .bottomTrailing))
                            .frame(height: 168)
                        VStack(alignment: .leading, spacing: 4) {
                            Text("LIS → FRA").font(.system(size: 13, weight: .semibold))
                                .foregroundStyle(.white.opacity(0.75))
                            Text(destination).font(.title.bold())
                                .foregroundStyle(.white).lineLimit(1)
                        }
                        .padding(18)
                    }

                    VStack(alignment: .leading, spacing: 12) {
                        row("calendar", "Dates", dates)
                        Divider()
                        row("person.2", "Travelers", travelers)
                        Divider()
                        row("suitcase", "Baggage", "Cabin + checked")
                    }
                    .padding(16)
                    .background(RoundedRectangle(cornerRadius: 16).fill(Color.gray.opacity(0.1)))

                    VStack(alignment: .leading, spacing: 10) {
                        Text("Price breakdown").font(.headline)
                        HStack {
                            Text("Flights")
                            Spacer()
                            Text("€1,120.00").monospacedDigit()
                        }
                        .font(.subheadline).foregroundStyle(.secondary)
                        HStack {
                            Text("Hotel · 6 nights")
                            Spacer()
                            Text("€128.00").monospacedDigit()
                        }
                        .font(.subheadline).foregroundStyle(.secondary)
                        Divider()
                        HStack {
                            Text("Total").font(.headline)
                            Spacer()
                            Text(total).font(.title3.weight(.semibold))
                                .monospacedDigit().lineLimit(1)
                        }
                    }
                    .padding(16)
                    .background(RoundedRectangle(cornerRadius: 16).fill(Color.gray.opacity(0.1)))
                }
                .padding(.horizontal, 20)
                .padding(.top, 4)
                .padding(.bottom, 12)
            }

            Divider()
            HStack(spacing: 12) {
                VStack(alignment: .leading, spacing: 2) {
                    Text("Total").font(.caption).foregroundStyle(.secondary)
                    Text(total).font(.headline).monospacedDigit().lineLimit(1)
                }
                Spacer(minLength: 8)
                Button(cta) {}
                    .buttonStyle(.borderedProminent)
                    .controlSize(.large)
                    .lineLimit(1)
            }
            .padding(.horizontal, 20)
            .padding(.vertical, 12)
        }
    }

    private func row(_ icon: String, _ title: String, _ value: String) -> some View {
        HStack(spacing: 12) {
            Image(systemName: icon).frame(width: 22).foregroundStyle(.secondary)
            Text(title).font(.subheadline).foregroundStyle(.secondary)
            Spacer()
            Text(value).font(.subheadline.weight(.medium)).lineLimit(1)
        }
    }
}
