#include <iostream>
using namespace std;

int main() {
    int n = 10;

    if (n > 0) {
        cout << "Positive";

        for (int i = 0; i < n; i++) {
            if (i == 5) {
                break;
            }
            cout << i;
        }
    }
    else {
        cout << "Non-positive";
    }

    return 0;
}