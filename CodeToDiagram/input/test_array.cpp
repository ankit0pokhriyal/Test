#include <iostream>
using namespace std;

int main() {
    int a[5] = {4, 2, 7, 1, 3};
    int n = 5;

    for (int i = 0; i < n; i++) {
        if (a[i] > 3) {
            a[i] = a[i] - 1;
        }
        cout << a[i] << " ";
    }

    return 0;
}
