import SwiftUI

// Good screens for ViewGuard's evidence run: expected to pass every grid state
// with no findings. Vertical stacking, no lineLimit, no fixed-size rows,
// system colors only, so large text just makes them taller.

struct MenuListView: View {
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Text("Menu").font(.largeTitle.bold())
                VStack(alignment: .leading, spacing: 12) {
                    MenuRow(name: "Flat white", price: "€3.50")
                    MenuRow(name: "Matcha latte", price: "€4.00")
                    MenuRow(name: "Almond croissant", price: "€3.00")
                }
                Button("Add to order") {}.buttonStyle(.borderedProminent).controlSize(.large)
                    .frame(maxWidth: .infinity)
            }
            .padding()
        }
    }
}

struct MenuRow: View {
    var name: String
    var price: String

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(name).font(.body.bold())
            Text(price).font(.body).foregroundStyle(.secondary)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

struct OrderHistoryView: View {
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Text("Orders").font(.largeTitle.bold())
                VStack(alignment: .leading, spacing: 12) {
                    OrderCard(title: "Order #1042", detail: "2 items · delivered 12 Dec")
                    OrderCard(title: "Order #1038", detail: "1 item · delivered 8 Dec")
                    OrderCard(title: "Order #1031", detail: "3 items · delivered 2 Dec")
                }
            }
            .padding()
        }
    }
}

struct OrderCard: View {
    var title: String
    var detail: String

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(title).font(.body.bold())
            Text(detail).font(.body).foregroundStyle(.secondary)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

struct SearchScreenView: View {
    @State private var query = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Search").font(.largeTitle.bold())
            TextField("Coffee, tea, pastry", text: $query)
                .textFieldStyle(.roundedBorder)
            Text("Try \"flat white\"").foregroundStyle(.secondary)
            Spacer()
        }
        .padding()
    }
}

struct AccountScreenView: View {
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Text("Account").font(.largeTitle.bold())
                Text("Member since 2024").font(.title3)
                Button("Edit profile") {}.buttonStyle(.bordered).controlSize(.large)
                Button("Sign out") {}.buttonStyle(.bordered).controlSize(.large)
            }
            .padding()
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }
}

struct ReceiptScreenView: View {
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 8) {
                Text("Receipt").font(.largeTitle.bold())
                Text("Flat white      €3.50").font(.body.monospaced())
                Text("Matcha latte    €4.00").font(.body.monospaced())
                Text("Total           €7.50").font(.body.monospaced().bold())
                Text("Card ending 4242").foregroundStyle(.secondary)
            }
            .padding()
        }
    }
}
