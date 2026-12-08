import { createContext, useContext, useReducer, useEffect } from 'react';
import { getItemFromStore, setItemToStore } from '../lib/utils';
import { settingsReducer, initialSettings } from '../reducers/SettingsReducer';

const SettingsContext = createContext({
  config: initialSettings,
  configDispatch: () => {},
});

const SettingsProvider = ({ children }) => {
  const [config, configDispatch] = useReducer(
    settingsReducer,
    getItemFromStore('rrm-settings', initialSettings)
  );

  useEffect(() => {
    setItemToStore('rrm-settings', JSON.stringify(config));
  }, [config]);

  return (
    <SettingsContext.Provider value={{ config, configDispatch }}>
      {children}
    </SettingsContext.Provider>
  );
};

export const useSettingsContext = () => useContext(SettingsContext);

export default SettingsProvider;

