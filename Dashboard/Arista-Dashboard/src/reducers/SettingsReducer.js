export const CHANGE_MODE = 'CHANGE_MODE';
export const CHANGE_DIRECTION = 'CHANGE_DIRECTION';
export const REFRESH = 'REFRESH';

export const settingsReducer = (state, action) => {
  switch (action.type) {
    case CHANGE_MODE:
      return { ...state, mode: action.payload };
    case CHANGE_DIRECTION:
      return { ...state, textDirection: action.payload };
    case REFRESH:
      return { ...state };
    default:
      return state;
  }
};

export const initialSettings = {
  mode: 'light',
  textDirection: 'ltr',
  locale: 'en-US',
};

