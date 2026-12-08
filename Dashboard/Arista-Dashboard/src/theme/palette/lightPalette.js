import { alpha } from '@mui/material/styles';
import { cssVarRgba, generatePaletteChannel } from 'lib/utils';
import {
  basic,
  blue,
  grey as colorGrey,
  green,
  lightBlue,
  orange,
  purple,
  red,
} from 'theme/palette/colors';

const common = generatePaletteChannel({ white: basic.white, black: basic.black });
const grey = generatePaletteChannel(colorGrey);

const primary = generatePaletteChannel({
  lighter: blue[50],
  light: blue[300],
  main: blue[500],
  dark: blue[700],
  darker: blue[900],
  contrastText: '#FFFFFF',
});
const secondary = generatePaletteChannel({
  lighter: orange[50],
  light: orange[300],
  main: orange[500],
  dark: orange[700],
  darker: orange[900],
  contrastText: '#FFFFFF',
});
const error = generatePaletteChannel({
  lighter: red[50],
  light: red[300],
  main: red[500],
  dark: red[600],
  darker: red[900],
});
const warning = generatePaletteChannel({
  lighter: orange[50],
  light: orange[300],
  main: orange[500],
  dark: orange[700],
  darker: orange[900],
  contrastText: '#FFFFFF',
});
const success = generatePaletteChannel({
  lighter: green[50],
  light: green[400],
  main: green[500],
  dark: green[700],
  darker: green[900],
});
const info = generatePaletteChannel({
  lighter: lightBlue[50],
  light: lightBlue[300],
  main: lightBlue[500],
  dark: lightBlue[700],
  darker: lightBlue[900],
  contrastText: common.white,
});
const neutral = generatePaletteChannel({
  lighter: grey[100],
  light: grey[600],
  main: grey[800],
  dark: grey[900],
  darker: grey[950],
  contrastText: common.white,
});

const action = generatePaletteChannel({
  active: blue[500],
  hover: blue[100],
  selected: blue[200],
  disabled: grey[400],
  disabledBackground: grey[200],
  focus: blue[300],
});
const divider = blue[200];
const menuDivider = cssVarRgba(blue['300Channel'], 0.3);
const dividerLight = cssVarRgba(blue['200Channel'], 0.5);
const text = generatePaletteChannel({
  primary: blue[900],
  secondary: blue[700],
  disabled: grey[400],
});
const background = generatePaletteChannel({
  default: blue[50],
  paper: basic.white,
  elevation1: blue[50],
  elevation2: blue[100],
  elevation3: blue[200],
  elevation4: blue[300],
  menu: basic.white,
  menuElevation1: blue[50],
  menuElevation2: blue[100],
});
const vibrant = {
  listItemHover: cssVarRgba(common.whiteChannel, 0.5),
  buttonHover: cssVarRgba(common.whiteChannel, 0.7),
  textFieldHover: cssVarRgba(common.whiteChannel, 0.7),
  text: {
    secondary: alpha('#1B150F', 0.76),
    disabled: alpha('#1B150F', 0.4),
  },
  overlay: cssVarRgba(common.whiteChannel, 0.7),
};
const chGrey = grey;
const chRed = generatePaletteChannel(red);
const chBlue = generatePaletteChannel(blue);
const chGreen = generatePaletteChannel(green);
const chOrange = generatePaletteChannel(orange);
const chLightBlue = generatePaletteChannel(lightBlue);

export const lightPalette = {
  common,
  grey,
  primary,
  secondary,
  error,
  warning,
  success,
  info,
  neutral,
  action,
  divider,
  dividerLight,
  menuDivider,
  text,
  background,
  vibrant,
  chGrey,
  chRed,
  chBlue,
  chGreen,
  chOrange,
  chLightBlue,
};
