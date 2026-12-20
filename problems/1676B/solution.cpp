#include <bits/stdc++.h>
using namespace std;

template<typename A, typename B> ostream& operator<<(ostream &os, const pair<A, B> &p) { return os << '(' << p.first << ", " << p.second << ')'; }
template<typename T_container, typename T = typename enable_if<!is_same<T_container, string>::value, typename T_container::value_type>::type> ostream& operator<<(ostream &os, const T_container &v) { os << '{'; string sep; for (const T &x : v) os << sep << x, sep = ", "; return os << '}'; }
void dbg_out() { cerr << endl; }
template<typename Head, typename... Tail> void dbg_out(Head H, Tail... T) { cerr << ' ' << H; dbg_out(T...); }
#ifdef LOCAL
#define dbg(...) cerr << "(" << #__VA_ARGS__ << "):", dbg_out(__VA_ARGS__)
#else
#define dbg(...)
#endif

#define fast ios_base::sync_with_stdio(false);cin.tie(NULL);
using ll = long long;
using ld = long double;
#define vll vector<ll>
#define vi vector<int>
#define sza(x) ((int)(x).size())
#define all(a) (a).begin(), (a).end()
#define yes cout << "YES" << "\n"
#define no cout << "NO" << "\n"
#define nl "\n"

const int maximum = INT_MAX;
const int minimum = INT_MIN;
const ll MOD = 1e9 + 7;
const ll INF = 1e18;   // "infinity" for ll; INF + INF still fits in ll
const int IINF = 1e9;  // "infinity" for int
const ld EPS = 1e-9;

// arr[i] == 1 if i is prime, else 0
vector<int> getSieve(int n){
   vi arr(n+1,1);
   arr[0]=0;
   if(n>=1) arr[1]=0;
   for(ll i=2;i*i<=n;i++){
       if(arr[i]==1){
           for(ll j=i*i;j<=n;j+=i){
               arr[j]=0;
           }
       }
   }
   return arr;
}

void solve() {
   
   return;
}


int main()
{
   fast;
   int t = 1;
   cin >> t;   // delete this line if the problem has only one test case
   while(t--)
       solve();
}

