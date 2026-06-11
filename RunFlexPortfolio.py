# -*- coding: utf-8 -*-
"""
Created on Thu Feb 16 20:06:55 2017
@author: Pfingsten Tobias
"""

# switches for testing
ActivateRedirectText = True
CatchErrors          = ActivateRedirectText # simple logic - for testing both off

import numpy as NP
import pandas as PD
import time 

import TP_Assets as TPA
import TP_FlexAssets as TPFlex
import TP_Portfolio as TPP
import copy

TabScenarios = "Scenarios"
StdFile = "Optimierung_Test.xlsx"

##### GUI  #############################################
########################################################
import tkinter as tk
from tkinter import scrolledtext
import sys


########################################################################
class RedirectText(object):
    """"""
    #----------------------------------------------------------------------
    def __init__(self, text_ctrl):
        """Constructor"""
        self.output = text_ctrl
    #----------------------------------------------------------------------
    def write(self, string):
        """"""
        self.output.insert(tk.END, string)
        self.output.see(tk.END) 
        self.output.update_idletasks()
        
########################################################################
class MyApp(object):
    """"""
    #----------------------------------------------------------------------
    def __init__(self, parent):
        """Constructor"""
        self.ScenarioFile = "" # initially none selected
        self.root = parent
        self.root.title("Portfolio optimization tool")
        self.frame = tk.Frame(parent)
        self.frame.pack()
 
        self.text = scrolledtext.ScrolledText(self.frame)
        self.text.pack()
        button_frame = tk.Frame(root)
        button_frame.pack(fill=tk.X, side=tk.BOTTOM)
 
        # redirect stdout
        #####################
        global stdOut
        stdOut = sys.stdout
        if ActivateRedirectText :
            redir = RedirectText(self.text)
            sys.stdout = redir
 
        btn = tk.Button(button_frame, text='Exit', command=self.Exit)
        btn2 = tk.Button(button_frame, text='New Run', command=self.Run)
        btn3 = tk.Button(button_frame, text='Load Scenarios', command=self.LoadScenarios)        
        button_frame.columnconfigure(0, weight=1)
        button_frame.columnconfigure(1, weight=1)
        btn.grid(row=0, column=0, sticky=tk.W+tk.E)
        btn2.grid(row=0, column=1, sticky=tk.W+tk.E)
        btn3.grid(row=0, column=2, sticky=tk.W+tk.E)

        #        self.Run()

    def LoadScenarios(self):
        from tkinter.filedialog import askopenfilename
        self.ScenarioFile = askopenfilename(title = "Select SCENARIO File")
        print('Selected Scenario File: ' + self.ScenarioFile)
    
    def Run(self):
        print('Launching portfolio optimization')
        print('--------------------------------')
        print('Please select the setup file')
        from tkinter.filedialog import askopenfilenames
        filenames = askopenfilenames(title = "Select SETUP File")
        for File in filenames:        
            print('... selected: ' + File)            
            #ScFile = askopenfilename(title = "Select SCENARIOS File (cancel for no scenario batch)")
            # MainScript(File)        
            if CatchErrors:
                try:
                    MainScript(File, ScFile = self.ScenarioFile)
                except Exception as inst:
                    print('ERROR ! No results written')
                    print(type(inst))
                    print(inst.args)
                    print(inst)
            else:
                MainScript(File, ScFile = self.ScenarioFile)
            time.sleep(0.5)
        print('*************** FINISHED *************')
            
        
    def Exit(self):
        global stdOut
        sys.stdout = stdOut            
        command=root.destroy()
            
            

def CreatePortf(AllData, TestAssets = False, Parameters = None):
    print("*** Creating Portfolio ***")
    # load the parameters in case not given
    # example: function may be called with fixed start/end (case of loop); else as in XLS
    if (Parameters is None):    
        Tab = "Parameters"
        #myData = PD.read_excel(io=File, sheet_name=Tab)
        myData = AllData[Tab].copy()
        myData.set_index("Parameter", inplace=True)
        Parameters = myData.Value.to_dict()
    
    # purely as abbreviation
    Start    = Parameters["StartTime"]
    End      = Parameters["EndTime"]
    StepSize = Parameters["TimeResolution"]
    
    
    # load the prices
    Tab = "Prices"
    # ColPrice = "Price" # column of price
    #Prices = PD.read_excel(io=File, sheet_name=Tab)
    Prices = AllData[Tab].copy()
    Prices.set_index('Date', inplace=True)
    Prices.sort_index(inplace=True)
    # check consistency
    if len(NP.unique(Prices.index.values)) != len(Prices.index.values):
        raise ValueError('Prices: Dates not unique. Please correct')
    #print('Data: '  + File)
    if Start==End:
        raise ValueError('Start time = End time')
    Portf = TPP.Portfolio(Name='Portf', StartTime = Start, EndTime = End, StepSize= StepSize, TimeUnit = Parameters["TimeUnit"])
    
    ######## load FLEX storages
    Tab = "FlexStorage"
    Storages = TPFlex.CreateFlexStorage(AllData = AllData, Tab = Tab, Parameters = Parameters, Start = Start, End = End, StepSize= StepSize, WACC = 0)
    
    for a in Storages:
        print("Adding..." + a.Name)
        # myP = Prices.reindex(a.Dates, method="ffill")
        # a.Price = myP[ColPrice].tolist()
        a.Price = [0.1]*a.nSteps
        a.SetupLP()
        if TestAssets==True:
            a.Optimize()
        Portf.AddAsset(a)
    del Storages
    
    ######## load storages
    Tab = "Storage"
    Storages = TPA.CreateStorage(AllData = AllData, Tab = Tab, Start = Start, Parameters = Parameters, End = End, StepSize= StepSize, WACC = 0)
    
    for a in Storages:
        print("Adding..." + a.Name)
        # myP = Prices.reindex(a.Dates, method="ffill")
        # a.Price = myP[ColPrice].tolist()
        a.Price = [0.1]*a.nSteps
        a.SetupLP()
        if TestAssets==True:
            a.Optimize()
        Portf.AddAsset(a)
    del Storages
    
    ######## load contracts
    Tabs = ["Contracts", "Contract Details", "Contract FuelQualities", "Contract Price Intervals"]
    Contracts = TPA.CreateContract(AllData = AllData, Tabs = Tabs, Start = Start, End = End, StepSize= StepSize, Prices = Prices, WACC = 0, Parameters = Parameters)
    
    for a in Contracts:
        print("Adding..." + a.Name)
        a.SetupLP()
        if TestAssets==True:
            a.Optimize()        
        Portf.AddAsset(a)
        if not all(Portf.Assets[-1].timeDelta == Portf.timeDelta):
            raise ValueError("Mismatch in TimeUnit Asset vs  Portfolio... "+ a.Name)
    del Contracts
    ######## load Flex contracts
    Tabs = ["FlexContracts", "FlexContract Details", "Contract FuelQualities"]
    FlexContracts= TPFlex.CreateFlexContract(AllData = AllData, Tabs = Tabs, Start = Start, End = End, StepSize= StepSize, Prices = Prices, WACC = 0, Parameters = Parameters)
    
    for a in FlexContracts:
        print("Adding..." + a.Name)
        a.SetupLP()
        if TestAssets==True:
            a.Optimize()        
        Portf.AddAsset(a)
        if not all(Portf.Assets[-1].timeDelta == Portf.timeDelta):
            raise ValueError("Mismatch in TimeUnit Asset vs  Portfolio... "+ a.Name)
    
    del FlexContracts
    
    ######## load Transport
    if "Shipping" in AllData.keys():
        Tab = "Shipping"
    elif "Transport" in AllData.keys():
        Tab = "Transport"        
    elif "Transmission" in AllData.keys():
        Tab = "Transmission"               
    else:
        raise ValueError('Need sheet defining transport/transmission/shipping')
    Transmission= AllData[Tab]
    Portf.TransmData = Transmission


    ###### load Coal Qualities (to account for different heat values)
    Tab = 'FuelQualities'
    try:
        # CQ = PD.read_excel(io = File, sheet_name = Tab)
        CQ = AllData[Tab].copy()
        try:
            CQ.set_index('CoalQuality', inplace = True)
        except:
            CQ.set_index('FuelQuality', inplace = True)            
        Portf.HeatingValues = CQ['HeatingValue'].to_dict()
    except:
        print('No Fuel Quality Tab found !! Setting all Heat Values to 1')
        pass
   
    ######## Parameters    
    Portf.Parameters = Parameters
    return Portf

def OptimizePortf(Portf):
    print("*** Setting up problem & optimizing Portfolio ***")
    ############ set up problem and OPTIMIZE
    print("Set up portfolio")
    Portf.SetupLP()
    print("Optimize portfolio")
    Portf.Optimize()
    return Portf

def WriteResults(Results):
    print("*** Writing Results ***")
    # are results one portfolio or list?
    IsList = type(Results) == list
    if not IsList: # in any case I want a list
        Results = [Results]
    #Parameters = Results[0].Parameters        
    OutFile = Results[0].Parameters["ResultFile"]
    
    ############ Write to XLS
    # Create a Pandas Excel writer using XlsxWriter as the engine.
    writer = PD.ExcelWriter(OutFile, engine='xlsxwriter')
    print("Writing results to .. "+OutFile)
   
    ############ Write Prices
    print("... extracting nodal prices")
    myData = []
    for iidx, Portf in enumerate(Results):
        myD = NP.hstack([NP.asmatrix(Portf.Dates).transpose(), Portf.NodalPrices])
        for idx, a in enumerate(Portf.Assets):
            myD = NP.hstack([myD, NP.asmatrix(a.Price).transpose()])
        if (iidx==0): # starting off
            myData = myD
        else:
            myData = NP.vstack([myData, myD])
    myC = list(Portf.NodeFuel)
    myC = ['Date'] + myC + Portf.AssetNames
    df = PD.DataFrame(myData, columns = myC)
    df.index.name = 'Index'
    df.to_excel(writer, sheet_name='Prices')
    
    ############ Write DISPATCH 
    myData = []
    for iidx, Portf in enumerate(Results):
        for idx, a in enumerate(Portf.Assets):
            print(" ... extracting and writing dispatch..." + a.Name)
            myD = NP.hstack([NP.asmatrix(a.Dates).transpose(), NP.tile(type(a).__name__, [1,a.nSteps]).transpose(), \
                                     NP.tile(a.Name, [1,a.nSteps]).transpose(), \
                                     NP.tile(a.NodeFuel, [1,a.nSteps]).transpose(), \
                                     a.x, a.x[:,0]+a.x[:,1], NP.asmatrix(a.Price).transpose(), \
                                     Portf.NodalPrices[:,Portf.NodeFuel.index(a.NodeFuel)]])
            if (idx ==0) and (iidx==0): # starting off
                myData = myD
            else:
                myData = NP.vstack([myData, myD])
        if Portf.nTransmissions>0:
            if len(Portf.Trans_keys)!=Portf.nTransmissions: raise ValueError('Bug! nTransmission not equal transmission keys')
        for idx in range(0,Portf.nTransmissions):
            # add transports into Node
            ### shifted transmission (adding duration of shipping)
            #Portf.TransmDuration[idx]
            myTransIn = NP.zeros((a.nSteps, 1))
            shift = Portf.TransmDuration[idx]
            if shift !=0:
                myTransIn[shift:] = Portf.transm[0:-shift,idx]
            else:
                myTransIn = Portf.transm[:,idx]
            myD = NP.hstack([NP.asmatrix(Portf.Dates).transpose(), NP.tile('Transport', [1,a.nSteps]).transpose(), NP.tile('ship in: '+ Portf.Trans_keys[idx], [1,a.nSteps]).transpose(), \
                             NP.tile(Portf.Trans_To[idx], [1,a.nSteps]).transpose(),  myTransIn ,NP.tile(0, [1,a.nSteps]).transpose(), myTransIn, \
                             NP.tile(NP.nan, [1,a.nSteps]).transpose(), Portf.NodalPrices[:,Portf.NodeFuel.index(Portf.Trans_To[idx])]   ])
            myData = NP.vstack([myData, myD])
            # add same transports out of nodes
            myD = NP.hstack([NP.asmatrix(Portf.Dates).transpose(), NP.tile('Transport', [1,a.nSteps]).transpose(), NP.tile('ship out: '+ Portf.Trans_keys[idx], [1,a.nSteps]).transpose(), \
                             NP.tile(Portf.Trans_From[idx], [1,a.nSteps]).transpose(),  NP.tile(0, [1,a.nSteps]).transpose(), -Portf.transm[:,idx], -Portf.transm[:,idx], \
                             NP.tile(NP.nan, [1,a.nSteps]).transpose(), Portf.NodalPrices[:,Portf.NodeFuel.index(Portf.Trans_From[idx])]   ])
            myData = NP.vstack([myData, myD])
            
    # write detailed dispatch        
    myC = ["Date",  "Type", "Asset", "Node_Fuel", "Dispatch In", "Dispatch Out", "Dispatch Total", "Asset Price", "Nodal Price"]
    df = PD.DataFrame(myData, columns = myC)
    df.index.name = 'Index'
    df.to_excel(writer, sheet_name='Dispatch')

    # write pivot of detailed dispatch
    df = PD.pivot_table(df, index = ['Date'], columns=['Asset'],  values = ['Dispatch Total'], \
                         aggfunc=[NP.sum], fill_value=0)
    df.to_excel(writer, sheet_name='Dispatch_Pivot')
    
    # write totals
    df = df.sum().transpose()
    df.index = df.index.droplevel([0,1])
    df = PD.DataFrame(df)
    df.rename(columns={0:'Dispatch'}, inplace = True)
    df.to_excel(writer, sheet_name='Total Dispatch')
    
    # write transmission output
    if not IsList:
        Portf = Results[0]
        if hasattr(Portf,'Trans_keys'):
            print(' ... extracting and writing transport')
            myC = Portf.Trans_keys 
            df = PD.DataFrame(Portf.transm, columns = myC)
            df.insert(loc=0, column='Date', value=NP.asmatrix(Portf.Dates).transpose())
            df.index.name = 'Index'
            df.to_excel(writer, sheet_name='Transmission')

    
    ############ Write Storage levels to File
    print(' ... extracting and writing storage levels')    
    myData = []
    for iidx, Portf in enumerate(Results):
        for idx, a in enumerate(Portf.Assets):
            if type(a).__name__ in ["Storage", "FlexStorage"]:
                print(" ... extracting and writing storage levels..."+ a.Name)
                myD = NP.hstack([NP.asmatrix(a.Dates).transpose(), NP.tile(a.Name, [1,a.nSteps]).transpose(), \
                                     NP.tile(a.Node, [1,a.nSteps]).transpose(), \
                                     NP.asmatrix(a.Level).transpose(), Portf.NodalPrices[:,Portf.Nodes.index(a.Node)]] )
                if (idx ==0) and (iidx==0): # starting off
                    myData = myD
                else:
                    myData = NP.vstack([myData, myD])
    myC = ["Date",  "Asset", "Node", "Fill Level", "Nodal Price"]
    df = PD.DataFrame(myData, columns = myC)
    df.index.name = 'Index'
    df.to_excel(writer, sheet_name='Storage Levels')
    
    
    ########### write specific parameters
    print(' ... extracting and writing parameters')    
    myList = []
    Portf = Results[0]
    for idx, a in enumerate(Portf.Assets):
        if hasattr(a,"OtherResults"):
            for key, value in a.OtherResults.items():
                myList.append([a.Name, key, value])
    df = PD.DataFrame(myList, columns = ["Asset", "Parameter", "Value"]) 
    df.index.name = 'Index'         
    df.to_excel(writer, sheet_name='OtherParameters')

    
    ########### write assed DCF    
    print(' ... extracting and writing DCF')    
    myList = []
    for Portf in Results:    
        for idx, a in enumerate(Portf.Assets):
            myList.append([Portf.StartTime, Portf.EndTime, a.Name, a.DCF])
        myList.append([Portf.StartTime, Portf.EndTime, "Total Portfolio", Portf.Value])    
    df = PD.DataFrame(myList, columns = ["Start", "End", "Asset", "Value"])          
    df.index.name = 'Index'    
    df = PD.pivot_table(df, index = ['Start', 'End'], columns=['Asset'],  values = ['Value'], \
                         aggfunc=[NP.sum], fill_value=0)
    df.to_excel(writer, sheet_name='DCF')


    # ############ Write detailed DCFs
    # print("... extracting detailed DCFs per asset")
    # myData = []
    # for iidx, Portf in enumerate(Results):
    #     myD = NP.asmatrix(Portf.Dates).transpose()
    #     for idx, a in enumerate(Portf.Assets):
    #         myD = NP.hstack([myD, NP.asmatrix(a.detailedDCF)])
    #     if (iidx==0): # starting off
    #         myData = myD
    #     else:
    #         myData = NP.vstack([myData, myD])
    # myC = ['Date'] + Portf.AssetNames
    # df = PD.DataFrame(myData, columns = myC)
    # df.index.name = 'Index'
    # df.to_excel(writer, sheet_name='DCF detailed')    


    ######## write "on-off"
    print(' ... extracting and writing On-Off')    
    ddf = PD.DataFrame()
    for Portf in Results:
        df = PD.DataFrame(index = Portf.Dates)
        for idx, a in enumerate(Portf.Assets):
            if hasattr(a,'MIP_run'):
                df[a.Name] = a.MIP_run['I'].T
        ddf = PD.concat([ddf, df])
    ddf.to_excel(writer, sheet_name='Running')

    writer.save()


###### main script
def MainScript(File, ScFile = ""):
    ########################### PREPARING ##############################################################
    # cash excel file, reading it all into memory
    AllData = PD.read_excel(File, sheet_name=None)
    ### potentially make loop over time steps
    Tab = "Parameters"
    #myData = PD.read_excel(io=File, sheet_name=Tab)
    myData = AllData[Tab].copy()
    myData.set_index("Parameter", inplace=True)
    Parameters = myData.Value.to_dict()
    #if not hasattr(Parameters,'TimeBlock'):
    if not 'TimeBlock' in Parameters.keys():
        Parameters['TimeBlock'] = NP.nan
    start_time = time.time()
    if 'CheckPortf' not in Parameters.keys(): # perform test of single assets
        Parameters['CheckPortf'] = False        
    if Parameters['CheckPortf']:
        print('******** In Test mode (parameter CheckPortf == True). Testing single assets in soft mode, no time blocks')
        Parameters['TimeBlock'] = NP.nan
        Parameters['SoftOpt']   = True
    ########################### RUNNING ##############################################################
    if PD.isnull(Parameters['TimeBlock']):
        if 'CheckPortf' not in Parameters.keys(): # perform test of single assets
            Parameters['CheckPortf'] = False        
        BasePortf = CreatePortf(AllData = AllData.copy(),  TestAssets = Parameters['CheckPortf'])
        BasePortf = OptimizePortf(BasePortf)    
        WriteResults(BasePortf)   
    else: # blockwise
        try:
            loopdates = PD.date_range(start= Parameters["StartTime"], end = Parameters["EndTime"], freq = Parameters['TimeBlock'] )
            loopdates = loopdates.values
            # ensure that the last entry is the END - even if the length does not fit
            loopdates[-1] = NP.datetime64(Parameters["EndTime"])
            # in case first entry is not start (e.g. weekly ranges)
            if loopdates[0] != NP.datetime64(Parameters["StartTime"]):
                loopdates = NP.insert(loopdates,0,NP.datetime64(Parameters["StartTime"]))
        except:
            raise ValueError('In Parameter "TimeBlock" we need a Pandas definition for time interval (e.g. h, d, 2d, ...) to define blockwise optimization')
        Results = []
        for idx in range(len(loopdates)-1):
            Parameters["StartTime"] = PD.Timestamp(loopdates[idx]).to_pydatetime()
            Parameters["EndTime"]   = PD.Timestamp(loopdates[idx+1]).to_pydatetime()
            print(' ... optimizing block .. ' + Parameters["StartTime"].strftime('%d.%m.%y %H')  + ' to ' + Parameters["EndTime"].strftime('%d.%m.%y %H') )
            BasePortf = CreatePortf(AllData=AllData.copy(), TestAssets = False, Parameters = Parameters)
            BasePortf = OptimizePortf(BasePortf)    
            Results.append(copy.deepcopy(BasePortf))
            time.sleep(0.01) # wait tiny bit to give GUI the chance to write output
        WriteResults(Results)   
    
    elapsed_time = time.time() - start_time
    print('Time: ' + '% 6.0f' %elapsed_time + ' s')

    ########################### SCENARIOS
    # load scenarios
    if (ScFile !="") and (not PD.isnull(Parameters['TimeBlock'])):
        raise NotImplementedError('Scenarios PLUS time blocks not implemented')
    if ScFile !="":
        BasePortf.Reset()        
        ScData = PD.read_excel(io=ScFile, sheet_name=TabScenarios)
        ScNames = ScData.Scenario.unique()
        
        StdResults = []
        
        for ScIdx, a in enumerate(ScNames):    
            Portf = copy.deepcopy(BasePortf)
            print("--------> reset to base scenario and adjust to -- " + str(a))
            myP = ScData[a == ScData.Scenario]
            for jdx, b in myP.iterrows():
                for No in range(0,Portf.nAssets):
                    if Portf.Assets[No].Name == b.Asset:
                        setattr(Portf.Assets[No], b.Parameter , b.Value)                
                        Portf.Assets[No].SetupLP()
            print("--> optimize")
            try:
                Portf = OptimizePortf(Portf)
            except Exception as errMsg:
                print("ERROR....")
            else:
                #            WriteResults(Portf)
                # collect scenario's main results
                StdResults.append([a, "Portfolio", "--", "Total Value", Portf.Value])
                for idx, aa in enumerate(Portf.Assets):
                    if hasattr(aa,"OtherResults"):
                        for key, value in aa.OtherResults.items():
                            StdResults.append([a, aa.Name, aa.NodeFuel, key, value])
                # collect dispatch totals
                for idx, aa in enumerate(Portf.Assets):
                    #StdResults.append([a, aa.Name, aa.NodeFuel, "Total Dispatch IN", NP.sum(aa.x[:,0])])
                    #StdResults.append([a, aa.Name, aa.NodeFuel, "Total Dispatch OUT", NP.sum(aa.x[:,1])])
                    StdResults.append([a, aa.Name, aa.NodeFuel, "Total Dispatch", NP.sum(aa.x[:,0])+NP.sum(aa.x[:,1])])
                ############ Write to XLS
                OutFile = "Scenarios_" + Portf.Parameters["ResultFile"]  
                # Create a Pandas Excel writer using XlsxWriter as the engine.
                writer = PD.ExcelWriter(OutFile, engine='xlsxwriter')
                print("**** Writing results to .. "+OutFile)
                df = PD.DataFrame(StdResults, columns = ["Scenario", "Asset","Node", "Parameter", "Value"]) 
                df.index.name = 'Index'
                df.to_excel(writer, sheet_name='Scenario Results')
                workbook  = writer.book
                # Add some cell formats.
                format1 = workbook.add_format({'text_wrap': 1, 'num_format': '#,##0'})
                worksheet = writer.sheets['Scenario Results']
                worksheet.set_column('A:F', 20, format1)
                
                writer.save()
    
                ############ Write DISPATCH to File
                myData = []
                for idx, aa in enumerate(Portf.Assets):
                    myD = NP.hstack([NP.tile(a, [1,aa.nSteps]).transpose(), NP.asmatrix(aa.Dates).transpose(), NP.tile(aa.Name, [1,aa.nSteps]).transpose(), \
                                             NP.tile(aa.NodeFuel, [1,aa.nSteps]).transpose(), \
                                             aa.x, aa.x[:,0]+aa.x[:,1], NP.asmatrix(aa.Price).transpose(), \
                                             Portf.NodalPrices[:,Portf.Nodes.index(aa.Node)]])
                    if idx ==0:
                        myData = myD
                    else:
                        myData = NP.vstack([myData, myD])    
                myC = ["Scenario", "Date",  "Asset", "Node", "Dispatch In", "Dispatch Out", "Dispatch Total", "Asset Price", "Nodal Price"]
                df = PD.DataFrame(myData, columns = myC)
                df.index.name = 'Index'                    
                if ScIdx ==0:
                    df.to_csv(Portf.Parameters["DetailFile"], mode='w')
                else:
                    df.to_csv(Portf.Parameters["DetailFile"], mode='a', header=False)                    


###########################################################################################################
###########################################################################################################
###########################################################################################################

if __name__ == "__main__" :

    root = tk.Tk()
    # root.geometry("800x600")
    app = MyApp(root)
    root.mainloop()


