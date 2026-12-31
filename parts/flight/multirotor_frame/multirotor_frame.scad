union() {
  translate([0.0, 0.0, 60.0]) {
  difference() {
  // bottom plate
cylinder(h=3.0, r=55.0, center=false, $fn=48);
  rotate([0.0, 0.0, 45.0]) {
  translate([32.0667568261897, 0.0, -1.0]) {
  cylinder(h=5.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([49.0, 0.0, -1.0]) {
  cylinder(h=5.0, r=1.733304968954141, center=false, $fn=16);
}
}
  rotate([0.0, 0.0, 135.0]) {
  translate([32.0667568261897, 0.0, -1.0]) {
  cylinder(h=5.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([49.0, 0.0, -1.0]) {
  cylinder(h=5.0, r=1.733304968954141, center=false, $fn=16);
}
}
  rotate([0.0, 0.0, 225.0]) {
  translate([32.0667568261897, 0.0, -1.0]) {
  cylinder(h=5.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([49.0, 0.0, -1.0]) {
  cylinder(h=5.0, r=1.733304968954141, center=false, $fn=16);
}
}
  rotate([0.0, 0.0, 315.0]) {
  translate([32.0667568261897, 0.0, -1.0]) {
  cylinder(h=5.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([49.0, 0.0, -1.0]) {
  cylinder(h=5.0, r=1.733304968954141, center=false, $fn=16);
}
}
  translate([0.0, 0.0, -1.0]) {
  cylinder(h=5.0, r=6.11754694924991, center=false, $fn=16);
}
  translate([-22.52426020501734, -11.0, -1.0]) {
  cube([3.0, 22.0, 5.0], center=false);
}
  translate([19.52426020501734, -11.0, -1.0]) {
  cube([3.0, 22.0, 5.0], center=false);
}
}
}
  translate([0.0, 0.0, 78.0]) {
  difference() {
  // top plate
cylinder(h=3.0, r=55.0, center=false, $fn=48);
  rotate([0.0, 0.0, 45.0]) {
  translate([32.0667568261897, 0.0, -1.0]) {
  cylinder(h=5.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([49.0, 0.0, -1.0]) {
  cylinder(h=5.0, r=1.733304968954141, center=false, $fn=16);
}
}
  rotate([0.0, 0.0, 135.0]) {
  translate([32.0667568261897, 0.0, -1.0]) {
  cylinder(h=5.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([49.0, 0.0, -1.0]) {
  cylinder(h=5.0, r=1.733304968954141, center=false, $fn=16);
}
}
  rotate([0.0, 0.0, 225.0]) {
  translate([32.0667568261897, 0.0, -1.0]) {
  cylinder(h=5.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([49.0, 0.0, -1.0]) {
  cylinder(h=5.0, r=1.733304968954141, center=false, $fn=16);
}
}
  rotate([0.0, 0.0, 315.0]) {
  translate([32.0667568261897, 0.0, -1.0]) {
  cylinder(h=5.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([49.0, 0.0, -1.0]) {
  cylinder(h=5.0, r=1.733304968954141, center=false, $fn=16);
}
}
  translate([0.0, 0.0, -1.0]) {
  cylinder(h=5.0, r=6.11754694924991, center=false, $fn=16);
}
  translate([15.25, 15.25, -1.0]) {
  cylinder(h=5.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([-15.25, 15.25, -1.0]) {
  cylinder(h=5.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([-15.25, -15.25, -1.0]) {
  cylinder(h=5.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([15.25, -15.25, -1.0]) {
  cylinder(h=5.0, r=1.733304968954141, center=false, $fn=16);
}
}
}
  rotate([0.0, 0.0, 45.0]) {
  translate([0.0, 0.0, 63.0]) {
  difference() {
  translate([26.0667568261897, -7.5, 0.0]) {
  cube([154.9332431738103, 15.0, 15.0], center=false);
}
  translate([25.0667568261897, -5.5, 2.0]) {
  cube([156.9332431738103, 11.0, 11.0], center=false);
}
  translate([32.0667568261897, 0.0, -1.0]) {
  cylinder(h=17.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([49.0, 0.0, -1.0]) {
  cylinder(h=17.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([103.0, 0.0, -1.0]) {
  cylinder(h=17.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([166.0, 0.0, -1.0]) {
  cylinder(h=17.0, r=1.733304968954141, center=false, $fn=16);
}
}
  difference() {
  union() {
  translate([151.0, -10.65, -3.15]) {
  cube([33.0, 21.3, 21.299999999999997], center=false);
}
  translate([181.0, -10.65, 13.149999999999999]) {
  cube([19.0, 21.3, 5.0], center=false);
}
  translate([200.0, 0.0, 13.149999999999999]) {
  cylinder(h=5.0, r=16.0, center=false, $fn=48);
}
}
  translate([150.0, -7.65, -0.1499999999999999]) {
  cube([31.0, 15.3, 15.299999999999999], center=false);
}
  translate([166.0, 0.0, -4.15]) {
  cylinder(h=23.299999999999997, r=1.733304968954141, center=false, $fn=16);
}
  translate([209.5, 0.0, 12.149999999999999]) {
  cylinder(h=7.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([200.0, 8.0, 12.149999999999999]) {
  cylinder(h=7.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([190.5, 0.0, 12.149999999999999]) {
  cylinder(h=7.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([200.0, -8.0, 12.149999999999999]) {
  cylinder(h=7.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([200.0, 0.0, 12.149999999999999]) {
  cylinder(h=7.0, r=4.078364632833273, center=false, $fn=16);
}
}
  difference() {
  union() {
  translate([88.0, -10.65, -3.15]) {
  cube([30.0, 21.3, 21.299999999999997], center=false);
}
  hull() {
  translate([92.0, -10.65, -3.15]) {
  rotate([-90.0, 0.0, 0.0]) {
  cylinder(h=8.0, r=4.0, center=false, $fn=16);
}
}
  translate([103.0, -10.65, -59.0]) {
  rotate([-90.0, 0.0, 0.0]) {
  cylinder(h=8.0, r=4.0, center=false, $fn=16);
}
}
}
  hull() {
  translate([114.0, -10.65, -3.15]) {
  rotate([-90.0, 0.0, 0.0]) {
  cylinder(h=8.0, r=4.0, center=false, $fn=16);
}
}
  translate([103.0, -10.65, -59.0]) {
  rotate([-90.0, 0.0, 0.0]) {
  cylinder(h=8.0, r=4.0, center=false, $fn=16);
}
}
}
}
  translate([87.0, -7.65, -0.1499999999999999]) {
  cube([32.0, 15.3, 15.299999999999999], center=false);
}
  translate([103.0, 0.0, -4.15]) {
  cylinder(h=23.299999999999997, r=1.733304968954141, center=false, $fn=16);
}
}
}
}
  rotate([0.0, 0.0, 135.0]) {
  translate([0.0, 0.0, 63.0]) {
  difference() {
  translate([26.0667568261897, -7.5, 0.0]) {
  cube([154.9332431738103, 15.0, 15.0], center=false);
}
  translate([25.0667568261897, -5.5, 2.0]) {
  cube([156.9332431738103, 11.0, 11.0], center=false);
}
  translate([32.0667568261897, 0.0, -1.0]) {
  cylinder(h=17.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([49.0, 0.0, -1.0]) {
  cylinder(h=17.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([103.0, 0.0, -1.0]) {
  cylinder(h=17.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([166.0, 0.0, -1.0]) {
  cylinder(h=17.0, r=1.733304968954141, center=false, $fn=16);
}
}
  difference() {
  union() {
  translate([151.0, -10.65, -3.15]) {
  cube([33.0, 21.3, 21.299999999999997], center=false);
}
  translate([181.0, -10.65, 13.149999999999999]) {
  cube([19.0, 21.3, 5.0], center=false);
}
  translate([200.0, 0.0, 13.149999999999999]) {
  cylinder(h=5.0, r=16.0, center=false, $fn=48);
}
}
  translate([150.0, -7.65, -0.1499999999999999]) {
  cube([31.0, 15.3, 15.299999999999999], center=false);
}
  translate([166.0, 0.0, -4.15]) {
  cylinder(h=23.299999999999997, r=1.733304968954141, center=false, $fn=16);
}
  translate([209.5, 0.0, 12.149999999999999]) {
  cylinder(h=7.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([200.0, 8.0, 12.149999999999999]) {
  cylinder(h=7.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([190.5, 0.0, 12.149999999999999]) {
  cylinder(h=7.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([200.0, -8.0, 12.149999999999999]) {
  cylinder(h=7.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([200.0, 0.0, 12.149999999999999]) {
  cylinder(h=7.0, r=4.078364632833273, center=false, $fn=16);
}
}
  difference() {
  union() {
  translate([88.0, -10.65, -3.15]) {
  cube([30.0, 21.3, 21.299999999999997], center=false);
}
  hull() {
  translate([92.0, -10.65, -3.15]) {
  rotate([-90.0, 0.0, 0.0]) {
  cylinder(h=8.0, r=4.0, center=false, $fn=16);
}
}
  translate([103.0, -10.65, -59.0]) {
  rotate([-90.0, 0.0, 0.0]) {
  cylinder(h=8.0, r=4.0, center=false, $fn=16);
}
}
}
  hull() {
  translate([114.0, -10.65, -3.15]) {
  rotate([-90.0, 0.0, 0.0]) {
  cylinder(h=8.0, r=4.0, center=false, $fn=16);
}
}
  translate([103.0, -10.65, -59.0]) {
  rotate([-90.0, 0.0, 0.0]) {
  cylinder(h=8.0, r=4.0, center=false, $fn=16);
}
}
}
}
  translate([87.0, -7.65, -0.1499999999999999]) {
  cube([32.0, 15.3, 15.299999999999999], center=false);
}
  translate([103.0, 0.0, -4.15]) {
  cylinder(h=23.299999999999997, r=1.733304968954141, center=false, $fn=16);
}
}
}
}
  rotate([0.0, 0.0, 225.0]) {
  translate([0.0, 0.0, 63.0]) {
  difference() {
  translate([26.0667568261897, -7.5, 0.0]) {
  cube([154.9332431738103, 15.0, 15.0], center=false);
}
  translate([25.0667568261897, -5.5, 2.0]) {
  cube([156.9332431738103, 11.0, 11.0], center=false);
}
  translate([32.0667568261897, 0.0, -1.0]) {
  cylinder(h=17.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([49.0, 0.0, -1.0]) {
  cylinder(h=17.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([103.0, 0.0, -1.0]) {
  cylinder(h=17.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([166.0, 0.0, -1.0]) {
  cylinder(h=17.0, r=1.733304968954141, center=false, $fn=16);
}
}
  difference() {
  union() {
  translate([151.0, -10.65, -3.15]) {
  cube([33.0, 21.3, 21.299999999999997], center=false);
}
  translate([181.0, -10.65, 13.149999999999999]) {
  cube([19.0, 21.3, 5.0], center=false);
}
  translate([200.0, 0.0, 13.149999999999999]) {
  cylinder(h=5.0, r=16.0, center=false, $fn=48);
}
}
  translate([150.0, -7.65, -0.1499999999999999]) {
  cube([31.0, 15.3, 15.299999999999999], center=false);
}
  translate([166.0, 0.0, -4.15]) {
  cylinder(h=23.299999999999997, r=1.733304968954141, center=false, $fn=16);
}
  translate([209.5, 0.0, 12.149999999999999]) {
  cylinder(h=7.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([200.0, 8.0, 12.149999999999999]) {
  cylinder(h=7.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([190.5, 0.0, 12.149999999999999]) {
  cylinder(h=7.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([200.0, -8.0, 12.149999999999999]) {
  cylinder(h=7.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([200.0, 0.0, 12.149999999999999]) {
  cylinder(h=7.0, r=4.078364632833273, center=false, $fn=16);
}
}
  difference() {
  union() {
  translate([88.0, -10.65, -3.15]) {
  cube([30.0, 21.3, 21.299999999999997], center=false);
}
  hull() {
  translate([92.0, -10.65, -3.15]) {
  rotate([-90.0, 0.0, 0.0]) {
  cylinder(h=8.0, r=4.0, center=false, $fn=16);
}
}
  translate([103.0, -10.65, -59.0]) {
  rotate([-90.0, 0.0, 0.0]) {
  cylinder(h=8.0, r=4.0, center=false, $fn=16);
}
}
}
  hull() {
  translate([114.0, -10.65, -3.15]) {
  rotate([-90.0, 0.0, 0.0]) {
  cylinder(h=8.0, r=4.0, center=false, $fn=16);
}
}
  translate([103.0, -10.65, -59.0]) {
  rotate([-90.0, 0.0, 0.0]) {
  cylinder(h=8.0, r=4.0, center=false, $fn=16);
}
}
}
}
  translate([87.0, -7.65, -0.1499999999999999]) {
  cube([32.0, 15.3, 15.299999999999999], center=false);
}
  translate([103.0, 0.0, -4.15]) {
  cylinder(h=23.299999999999997, r=1.733304968954141, center=false, $fn=16);
}
}
}
}
  rotate([0.0, 0.0, 315.0]) {
  translate([0.0, 0.0, 63.0]) {
  difference() {
  translate([26.0667568261897, -7.5, 0.0]) {
  cube([154.9332431738103, 15.0, 15.0], center=false);
}
  translate([25.0667568261897, -5.5, 2.0]) {
  cube([156.9332431738103, 11.0, 11.0], center=false);
}
  translate([32.0667568261897, 0.0, -1.0]) {
  cylinder(h=17.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([49.0, 0.0, -1.0]) {
  cylinder(h=17.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([103.0, 0.0, -1.0]) {
  cylinder(h=17.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([166.0, 0.0, -1.0]) {
  cylinder(h=17.0, r=1.733304968954141, center=false, $fn=16);
}
}
  difference() {
  union() {
  translate([151.0, -10.65, -3.15]) {
  cube([33.0, 21.3, 21.299999999999997], center=false);
}
  translate([181.0, -10.65, 13.149999999999999]) {
  cube([19.0, 21.3, 5.0], center=false);
}
  translate([200.0, 0.0, 13.149999999999999]) {
  cylinder(h=5.0, r=16.0, center=false, $fn=48);
}
}
  translate([150.0, -7.65, -0.1499999999999999]) {
  cube([31.0, 15.3, 15.299999999999999], center=false);
}
  translate([166.0, 0.0, -4.15]) {
  cylinder(h=23.299999999999997, r=1.733304968954141, center=false, $fn=16);
}
  translate([209.5, 0.0, 12.149999999999999]) {
  cylinder(h=7.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([200.0, 8.0, 12.149999999999999]) {
  cylinder(h=7.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([190.5, 0.0, 12.149999999999999]) {
  cylinder(h=7.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([200.0, -8.0, 12.149999999999999]) {
  cylinder(h=7.0, r=1.733304968954141, center=false, $fn=16);
}
  translate([200.0, 0.0, 12.149999999999999]) {
  cylinder(h=7.0, r=4.078364632833273, center=false, $fn=16);
}
}
  difference() {
  union() {
  translate([88.0, -10.65, -3.15]) {
  cube([30.0, 21.3, 21.299999999999997], center=false);
}
  hull() {
  translate([92.0, -10.65, -3.15]) {
  rotate([-90.0, 0.0, 0.0]) {
  cylinder(h=8.0, r=4.0, center=false, $fn=16);
}
}
  translate([103.0, -10.65, -59.0]) {
  rotate([-90.0, 0.0, 0.0]) {
  cylinder(h=8.0, r=4.0, center=false, $fn=16);
}
}
}
  hull() {
  translate([114.0, -10.65, -3.15]) {
  rotate([-90.0, 0.0, 0.0]) {
  cylinder(h=8.0, r=4.0, center=false, $fn=16);
}
}
  translate([103.0, -10.65, -59.0]) {
  rotate([-90.0, 0.0, 0.0]) {
  cylinder(h=8.0, r=4.0, center=false, $fn=16);
}
}
}
}
  translate([87.0, -7.65, -0.1499999999999999]) {
  cube([32.0, 15.3, 15.299999999999999], center=false);
}
  translate([103.0, 0.0, -4.15]) {
  cylinder(h=23.299999999999997, r=1.733304968954141, center=false, $fn=16);
}
}
}
}
}
