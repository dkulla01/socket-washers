import argparse
import subprocess
import os
import re
#python washerGenrator.py --height 36.95 --hole_diameter 11.2 --wall_thickness 5 --min_width 15.875 --adjust_for_socket
#python washerGenrator.py --height 36.95 --wall_thickness 0 --hole_diameter 11.2  --min_width 25 
# Function to find openscad executable
def find_openscad():
    search_folders = ['C:\\Program Files', 'C:\\Program Files (x86)']
    for folder in search_folders:
        for root, dirs, files in os.walk(folder):
            if 'openscad.exe' in files:
                return os.path.join(root, 'openscad.exe')
    return None
#ENGRV_TEXTS= ["22","23", "24", "25", "26", "27", "28", "29", "30", "31", "32", "33", "34", "35","36","37","38","39","40", ] #5mm wall #7mm wall for impact
#ENGRV_TEXTS= ["7/8",'15/16', '1', '1 1/16', '1 1/8', '1 3/16', '1 1/4', '1 5/16', '1 1/2','1 9/16','1 5/8',] #5mm wall #7mm wall for impact
#ENGRV_TEXTS= ["1/4","5/16","3/8","7/16","1/2","9/16","19/32","5/8","21/32","11/16","3/4","25/32","13/16",] #3.75 for regular 5mm wall for impact
#ENGRV_TEXTS= ["5.5","6","7","8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21"] #3.75 for regular 5mm wall for impact
ENGRV_TEXTS=['E4', 'E5', 'E6', 'E7', 'E8', 'E10', 'E11', 'E12', 'E14', 'E16', 'E18', 'E20','E22'] #1/2 inch drive --min_width 25mm 3/8 drive --min_width 20mm 1/4 inch --min_width 11.75

def text_to_metric(text):
    
    # Remove all letters from the text
    text = re.sub(r'[A-Za-z]', '', text)

    if text.find("/") == -1:
        return float(text)
    parts = text.split()

    if len(parts) == 2:
        whole_number = int(parts[0])
        numerator, denominator = map(int, parts[1].split('/'))
        inches = whole_number + numerator / denominator
    elif len(parts) == 1 and '/' in parts[0]:
        numerator, denominator = map(int, parts[0].split('/'))
        inches = numerator / denominator
    else:
        inches = float(parts[0])

    return inches * 25.4

def calculateWidth(engrave_text,min_width,adjust_for_socket,wall_thickness ):
    inputWidth = min_width
    if (adjust_for_socket):
        inputWidth = text_to_metric(engrave_text)
        
        
    width = inputWidth + (2 * wall_thickness)
    if (inputWidth<min_width):
        width = min_width + (2 * wall_thickness)
    print(width)
    return width
    
def generate_openscad_code(engrave_text, height, hole_diameter, wall_thickness, min_width,adjust_for_socket):
    width = calculateWidth(engrave_text,min_width,adjust_for_socket,wall_thickness )
    code = f"""
    use <fillets3d.scad>;
    width = {width};
    height = {height};
    thickness = 2;
    edge_thickness = 2;
    letter_offset = edge_thickness +.3 ;
    hole_diameter = {hole_diameter};
    engrave_depth = 1;
    engrave_text = "{engrave_text}";

    module rectangle_with_hole() {{
        difference() {{
	topBottomFillet(b = 0, t = thickness*2, r = 1, s = 15)
    	translate([0,0,thickness])
            union() {{
                cube([width, height, thickness]);
                translate([0, height, -edge_thickness])
                    cube([width, edge_thickness, 2*edge_thickness]);
                translate([0, -edge_thickness, -edge_thickness])
                    cube([width, edge_thickness, thickness*2]);
            }}
            translate([width/2, height/2, thickness*2])
                cylinder(r=hole_diameter/2, h=thickness*2, center=true);
 translate([width/2, height-letter_offset, thickness*2 - engrave_depth])
                rotate([0, 0, 180])
                linear_extrude(height = engrave_depth)
                text(engrave_text, valign="center", halign="center", size=6, font = "Calibri:style=Bold");
            translate([width/2, letter_offset , thickness*2 - engrave_depth])
                linear_extrude(height = engrave_depth)
                text(engrave_text, valign="center", halign="center", size=6, font = "Calibri:style=Bold");
        }}

    }}
    
        rectangle_with_hole();
    """
    return code

def main():
    parser = argparse.ArgumentParser(description="Generate STL files from OpenSCAD with different engravings.")
    parser.add_argument("--height", type=float, required=True, help="height of the washer that spans across the t-slot. If the slot is 20mm across set this to 20.1")
    parser.add_argument("--hole_diameter", type=float, required=True, help="Diameter of the center hole")
    parser.add_argument("--wall_thickness", type=float, required=True, help="accounts for the total thickness of the socket. The inner diameter is given by the size and the width of the washer is then calculated by adding the thickness of the socket wall * 2. Otherwise, the sockets will overhang the washer and create gaps.")
    parser.add_argument("--min_width", type=float, required=True, help="Minimum allowable width of the washer")
    parser.add_argument("--adjust_for_socket", action='store_true', required=False, help="Pass this argument and the width of the washer will be autocalculated based on size and wall thickness.Otherwise, it will be whatever is specified for min_width.")


    args = parser.parse_args()

    # Locate openscad executable
    openscad_path = find_openscad()
    if openscad_path is None:
        print("Could not find openscad.exe")
        return

    for text in ENGRV_TEXTS:
        sanitized_text = text.replace(' ', '_').replace('/', '_')
        scad_filename = f"washer_{sanitized_text}.scad"
        stl_filename = f"washer_{sanitized_text}.stl" #for labeled
        #stl_filename = f"washer_{calculateWidth(text,args.min_width,args.adjust_for_socket,args.wall_thickness )}mm.stl" #for blanks


        with open(scad_filename, "w") as file:
            file.write(generate_openscad_code(text, args.height, args.hole_diameter, args.wall_thickness, args.min_width,args.adjust_for_socket))

        subprocess.run([openscad_path, "-o", stl_filename, scad_filename])
        os.remove(scad_filename)

if __name__ == "__main__":
    main()
